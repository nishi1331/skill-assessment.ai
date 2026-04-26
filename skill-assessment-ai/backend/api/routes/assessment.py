"""Assessment endpoints."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import hashlib
import re
from PyPDF2 import PdfReader
import pdfplumber
from docx import Document
import io

from ...models.jd import JobDescription
from ...models.resume import Resume
from ...models.conversation import Transcript, ConversationTurn
from ...models.assessment import Assessment
from ...models.learning_plan import LearningPlan
from ...extraction.jd_parser import JDParser
from ...extraction.resume_parser import ResumeParser
from ...storage.sqlite import SQLiteStorage
from ..deps import (
    get_jd_parser,
    get_resume_parser,
    get_storage,
    get_scorer,
    get_adjacency_graph,
    get_orchestrator,
    get_plan_generator,
    get_llm_client
)
from ...scoring.scorer import DeterministicScorer
from ...skills.adjacency import SkillAdjacencyGraph
from ...agents.orchestrator import ConversationOrchestrator
from ...learning.plan_generator import LearningPlanGenerator
from ...llm.client import ILLMClient
from ...core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()


# Request/Response Models

class StartAssessmentRequest(BaseModel):
    """Request to start a new assessment."""
    jd_text: str
    resume_text: str


class StartAssessmentResponse(BaseModel):
    """Response with session details."""
    session_id: str
    jd: JobDescription
    resume: Resume
    first_question: str
    first_skill: str
    message: str


class SubmitAnswerRequest(BaseModel):
    """Request to submit an answer."""
    session_id: str
    turn_id: int
    answer: str


class NextQuestionResponse(BaseModel):
    """Response with next question."""
    turn_id: int
    skill_name: str
    question: str
    is_complete: bool
    difficulty: str | None = None
    rationale: str | None = None
    skill_progress: dict | None = None  # {"current": 1, "total": 3} for this skill
    feedback: str | None = None  # AI reaction to previous answer
    is_followup: bool = False  # True if staying on same skill


class GetAssessmentResponse(BaseModel):
    """Assessment result response."""
    assessment: Assessment
    learning_plan: Optional[LearningPlan] = None


class ResumeOptimizeRequest(BaseModel):
    """Request to optimize resume against a job description."""
    resume_text: str
    jd_text: str


class BulletRewrite(BaseModel):
    """Suggested resume bullet rewrite."""
    before: str
    after: str


class ResumeOptimizeResponse(BaseModel):
    """Resume optimization response."""
    missing_keywords: list[str]
    ats_score: int
    bullet_rewrites: list[BulletRewrite]
    sections_present: list[str]
    keyword_coverage: float


# Helper functions

def extract_text_from_pdf(file_bytes: bytes, filename: str) -> str:
    """Extract text from PDF file bytes with multiple fallback parsers."""
    logger.info(f"Extracting text from PDF: {filename} ({len(file_bytes)} bytes)")

    # Validate file is actually a PDF
    if len(file_bytes) < 5:
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' is too small ({len(file_bytes)} bytes) to be a valid PDF"
        )

    # Check for PDF header
    header = file_bytes[:4]
    if header != b'%PDF':
        raise HTTPException(
            status_code=400,
            detail=f"File '{filename}' does not appear to be a valid PDF (missing PDF header). "
                   "Please ensure the file is actually a PDF document."
        )

    pypdf2_error = None
    pdfplumber_error = None

    # Try PyPDF2 first (faster)
    try:
        logger.info(f"Trying PyPDF2 parser for {filename}...")
        pdf_file = io.BytesIO(file_bytes)
        reader = PdfReader(pdf_file, strict=False)

        text = ""
        page_count = len(reader.pages)
        logger.info(f"PDF has {page_count} pages")

        for i, page in enumerate(reader.pages):
            try:
                page_text = page.extract_text()
                text += page_text + "\n"
                logger.debug(f"Extracted {len(page_text)} chars from page {i+1}")
            except Exception as page_error:
                logger.warning(f"Failed to extract text from page {i+1}: {page_error}")
                continue

        extracted = text.strip()
        if extracted:
            logger.info(f"PyPDF2 successfully extracted {len(extracted)} characters")
            return extracted
        else:
            pypdf2_error = "PDF appears to be empty or contains no extractable text"
            logger.warning(f"PyPDF2 extracted no text from {filename}")

    except Exception as e:
        pypdf2_error = f"{type(e).__name__}: {str(e)}"
        logger.warning(f"PyPDF2 failed for {filename}: {pypdf2_error}")

    # Try pdfplumber as fallback (more robust for damaged PDFs)
    try:
        logger.info(f"Trying pdfplumber parser for {filename}...")
        pdf_file = io.BytesIO(file_bytes)

        with pdfplumber.open(pdf_file) as pdf:
            text = ""
            page_count = len(pdf.pages)
            logger.info(f"pdfplumber found {page_count} pages")

            for i, page in enumerate(pdf.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
                        logger.debug(f"Extracted {len(page_text)} chars from page {i+1}")
                except Exception as page_error:
                    logger.warning(f"pdfplumber failed on page {i+1}: {page_error}")
                    continue

            extracted = text.strip()
            if extracted:
                logger.info(f"pdfplumber successfully extracted {len(extracted)} characters")
                return extracted
            else:
                pdfplumber_error = "PDF appears to be empty or contains no extractable text"
                logger.warning(f"pdfplumber extracted no text from {filename}")

    except Exception as e:
        pdfplumber_error = f"{type(e).__name__}: {str(e)}"
        logger.error(f"pdfplumber also failed for {filename}: {pdfplumber_error}")

    # Both parsers failed - provide detailed error message
    logger.error(f"All PDF parsers failed for {filename}")
    logger.error(f"  PyPDF2 error: {pypdf2_error}")
    logger.error(f"  pdfplumber error: {pdfplumber_error}")

    # Determine most helpful error message
    error_details = []
    if pypdf2_error:
        error_details.append(f"PyPDF2: {pypdf2_error}")
    if pdfplumber_error:
        error_details.append(f"pdfplumber: {pdfplumber_error}")

    combined_errors = " | ".join(error_details)

    if any("EOF" in str(err) for err in [pypdf2_error, pdfplumber_error]):
        detail_msg = (
            f"PDF '{filename}' appears to be corrupted or incomplete (file size: {len(file_bytes)} bytes).\n\n"
            "This file cannot be parsed by any available PDF reader. Please try:\n"
            "1. Re-download or re-save the PDF from the original source\n"
            "2. Open the PDF in a viewer (Adobe, Preview, etc.) and export/save as a new PDF\n"
            "3. Convert it to DOCX or TXT format\n"
            "4. Use the 'Paste Text' option in the UI to copy-paste the content directly\n\n"
            f"Technical details: {combined_errors}"
        )
    elif any("encrypted" in str(err).lower() for err in [pypdf2_error, pdfplumber_error]):
        detail_msg = (
            f"PDF '{filename}' is password-protected or encrypted.\n"
            "Please save an unprotected version of the PDF."
        )
    elif any("empty" in str(err).lower() for err in [pypdf2_error, pdfplumber_error]):
        detail_msg = (
            f"PDF '{filename}' contains no extractable text.\n"
            "This may be an image-based PDF (scanned document). Please try:\n"
            "1. Converting to text format using OCR\n"
            "2. Using the 'Paste Text' option to manually enter the content\n"
            "3. Converting to an editable DOCX format"
        )
    else:
        detail_msg = (
            f"Failed to parse PDF '{filename}' ({len(file_bytes)} bytes).\n\n"
            "Please try:\n"
            "1. Converting to DOCX or TXT format\n"
            "2. Using the 'Paste Text' option in the UI\n"
            "3. Opening and re-saving the PDF in a different viewer\n\n"
            f"Technical details: {combined_errors}"
        )

    raise HTTPException(status_code=400, detail=detail_msg)


def extract_text_from_docx(file_bytes: bytes, filename: str) -> str:
    """Extract text from DOCX file bytes."""
    try:
        logger.info(f"Extracting text from DOCX: {filename} ({len(file_bytes)} bytes)")
        docx_file = io.BytesIO(file_bytes)
        doc = Document(docx_file)

        paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
        text = "\n".join(paragraphs)

        if not text.strip():
            raise ValueError("DOCX appears to be empty or contains no text")

        logger.info(f"Successfully extracted {len(text)} characters from DOCX")
        return text.strip()
    except Exception as e:
        logger.error(f"Failed to extract text from DOCX {filename}: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Failed to parse DOCX '{filename}': {str(e)}")


def extract_text_from_file(file_bytes: bytes, filename: str) -> str:
    """
    Extract text from uploaded file based on extension.

    Supported formats: PDF, DOCX, TXT
    """
    if not filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    ext = filename.lower().split('.')[-1] if '.' in filename else ''
    logger.info(f"Processing file: {filename} (extension: {ext}, size: {len(file_bytes)} bytes)")

    if not file_bytes:
        raise HTTPException(status_code=400, detail=f"File '{filename}' is empty")

    try:
        if ext == 'pdf':
            return extract_text_from_pdf(file_bytes, filename)
        elif ext == 'docx':
            return extract_text_from_docx(file_bytes, filename)
        elif ext == 'doc':
            raise HTTPException(
                status_code=400,
                detail=(
                    "Legacy .doc files are not supported. Please convert the file "
                    "to .docx, .pdf, or .txt and upload again."
                )
            )
        elif ext == 'txt':
            text = file_bytes.decode('utf-8')
            if not text.strip():
                raise ValueError("Text file is empty")
            logger.info(f"Successfully read {len(text)} characters from TXT file")
            return text.strip()
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format '.{ext}'. Supported formats: PDF, DOCX, TXT"
            )
    except HTTPException:
        raise
    except UnicodeDecodeError as e:
        logger.error(f"Failed to decode text file {filename}: {str(e)}")
        raise HTTPException(status_code=400, detail=f"File '{filename}' is not valid UTF-8 text")
    except Exception as e:
        logger.error(f"Unexpected error processing file {filename}: {type(e).__name__}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to process file '{filename}': {str(e)}")


STOPWORDS = {
    "and", "the", "for", "with", "that", "this", "from", "you", "your", "are",
    "will", "have", "has", "our", "their", "using", "use", "work", "team",
    "experience", "years", "skills", "ability", "role", "candidate", "build",
    "develop", "software", "engineer", "engineering", "preferred", "required"
}


def extract_keywords(text: str) -> set[str]:
    """Extract demo-friendly technical keywords from free text."""
    tokens = re.findall(r"\b[A-Za-z][A-Za-z0-9+#.\-]{2,}\b", text)
    keywords = set()
    for token in tokens:
        normalized = token.strip(".,:;()[]{}").lower()
        if normalized and normalized not in STOPWORDS and len(normalized) >= 3:
            keywords.add(normalized)
    return keywords


def detect_resume_sections(resume_text: str) -> list[str]:
    """Detect common resume sections with simple headings."""
    section_patterns = {
        "summary": r"\b(summary|profile|objective)\b",
        "experience": r"\b(experience|employment|work history)\b",
        "skills": r"\b(skills|technical skills|technologies)\b",
        "education": r"\b(education|degree|university|college)\b",
        "projects": r"\b(projects|portfolio)\b",
    }
    lower_resume = resume_text.lower()
    return [
        section
        for section, pattern in section_patterns.items()
        if re.search(pattern, lower_resume)
    ]


def deterministic_bullet_rewrites(resume_text: str, missing_keywords: list[str]) -> list[BulletRewrite]:
    """Create deterministic fallback rewrites when the LLM is unavailable."""
    bullets = [
        line.strip(" -\t")
        for line in resume_text.splitlines()
        if len(line.strip()) > 30 and not line.strip().endswith(":")
    ]
    keyword_phrase = ", ".join(missing_keywords[:3]) if missing_keywords else "target role requirements"
    rewrites = []
    for bullet in bullets[:2]:
        rewrites.append(
            BulletRewrite(
                before=bullet[:220],
                after=f"Improved {keyword_phrase} outcomes by applying relevant engineering practices, documenting trade-offs, and measuring impact."
            )
        )
    return rewrites


# Endpoints

@router.post("/assess/upload-start", response_model=StartAssessmentResponse)
async def start_assessment_with_files(
    jd_file: UploadFile = File(...),
    resume_file: UploadFile = File(...),
    jd_parser: JDParser = Depends(get_jd_parser),
    resume_parser: ResumeParser = Depends(get_resume_parser),
    orchestrator: ConversationOrchestrator = Depends(get_orchestrator)
) -> StartAssessmentResponse:
    """
    Start assessment with file uploads.

    Supported formats: PDF, DOCX, TXT

    Extracts text from uploaded files and starts assessment.
    """
    logger.info(
        f"Starting assessment with file uploads - JD: {jd_file.filename}, Resume: {resume_file.filename}"
    )

    try:
        # Extract JD text
        jd_bytes = await jd_file.read()
        jd_text = extract_text_from_file(jd_bytes, jd_file.filename)
        logger.info(f"Extracted JD text: {len(jd_text)} characters")

        # Extract Resume text
        resume_bytes = await resume_file.read()
        resume_text = extract_text_from_file(resume_bytes, resume_file.filename)
        logger.info(f"Extracted resume text: {len(resume_text)} characters")

        # Parse JD
        logger.info("Parsing job description...")
        jd = await jd_parser.parse(jd_text)
        logger.info(
            f"Parsed JD: {jd.title}, {len(jd.required_skills)} required skills, "
            f"{len(jd.nice_to_have_skills)} nice-to-have skills"
        )

        # Parse resume
        logger.info("Parsing resume...")
        resume = await resume_parser.parse(resume_text)
        total_skills = len(resume.claimed_skills) + len(resume.inferred_skills)
        logger.info(
            f"Parsed resume: {resume.candidate_name or 'Unknown'}, {total_skills} skills "
            f"({len(resume.claimed_skills)} claimed, {len(resume.inferred_skills)} inferred), "
            f"{len(resume.experiences)} experiences"
        )

        # Generate session ID
        session_data = f"{jd.id}:{resume.id}:{datetime.utcnow().isoformat()}"
        session_id = f"sess_{hashlib.md5(session_data.encode()).hexdigest()[:12]}"
        logger.info(f"Generated session ID: {session_id}")

        # Start assessment
        logger.info("Starting assessment conversation...")
        transcript, first_question = await orchestrator.start_assessment(
            jd=jd,
            resume=resume,
            session_id=session_id
        )

        # Get first skill from metadata
        assessment_order = transcript.metadata.get("assessment_order", [])
        first_skill = assessment_order[0] if assessment_order else "Unknown"

        logger.info(
            f"Assessment started successfully - Session: {session_id}, "
            f"First skill: {first_skill}, Skills to assess: {len(assessment_order)}"
        )

        return StartAssessmentResponse(
            session_id=session_id,
            jd=jd,
            resume=resume,
            first_question=first_question,
            first_skill=first_skill,
            message=f"Assessment session started. Assessing {len(jd.required_skills)} required skills."
        )

    except HTTPException:
        # Re-raise HTTP exceptions (already logged)
        raise
    except ValueError as e:
        logger.error(f"Validation error during assessment start: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(
            f"Unexpected error starting assessment: {type(e).__name__}: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail=f"Internal error starting assessment: {str(e)}"
        )


@router.post("/assess/start", response_model=StartAssessmentResponse)
async def start_assessment(
    request: StartAssessmentRequest,
    jd_parser: JDParser = Depends(get_jd_parser),
    resume_parser: ResumeParser = Depends(get_resume_parser),
    orchestrator: ConversationOrchestrator = Depends(get_orchestrator)
) -> StartAssessmentResponse:
    """
    Start a new skill assessment with text input.

    Parses JD and resume, creates a new session, and returns the first question.
    """
    logger.info(
        f"Starting assessment with text input - JD: {len(request.jd_text)} chars, "
        f"Resume: {len(request.resume_text)} chars"
    )

    try:
        # Validate inputs
        if not request.jd_text.strip():
            raise HTTPException(status_code=400, detail="Job description cannot be empty")
        if not request.resume_text.strip():
            raise HTTPException(status_code=400, detail="Resume cannot be empty")

        # Parse JD
        logger.info("Parsing job description...")
        jd = await jd_parser.parse(request.jd_text)
        logger.info(
            f"Parsed JD: {jd.title}, {len(jd.required_skills)} required skills, "
            f"{len(jd.nice_to_have_skills)} nice-to-have skills"
        )

        # Parse resume
        logger.info("Parsing resume...")
        resume = await resume_parser.parse(request.resume_text)
        total_skills = len(resume.claimed_skills) + len(resume.inferred_skills)
        logger.info(
            f"Parsed resume: {resume.candidate_name or 'Unknown'}, {total_skills} skills "
            f"({len(resume.claimed_skills)} claimed, {len(resume.inferred_skills)} inferred), "
            f"{len(resume.experiences)} experiences"
        )

        # Generate session ID
        session_data = f"{jd.id}:{resume.id}:{datetime.utcnow().isoformat()}"
        session_id = f"sess_{hashlib.md5(session_data.encode()).hexdigest()[:12]}"
        logger.info(f"Generated session ID: {session_id}")

        # Start assessment and get first question
        logger.info("Starting assessment conversation...")
        transcript, first_question = await orchestrator.start_assessment(
            jd=jd,
            resume=resume,
            session_id=session_id
        )

        # Get first skill from metadata
        assessment_order = transcript.metadata.get("assessment_order", [])
        first_skill = assessment_order[0] if assessment_order else "Unknown"

        logger.info(
            f"Assessment started successfully - Session: {session_id}, "
            f"First skill: {first_skill}, Skills to assess: {len(assessment_order)}"
        )

        return StartAssessmentResponse(
            session_id=session_id,
            jd=jd,
            resume=resume,
            first_question=first_question,
            first_skill=first_skill,
            message=f"Assessment session started. Assessing {len(jd.required_skills)} required skills."
        )

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except ValueError as e:
        logger.error(f"Validation error during assessment start: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(
            f"Unexpected error starting assessment: {type(e).__name__}: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail=f"Internal error starting assessment: {str(e)}"
        )


@router.post("/assess/submit", response_model=NextQuestionResponse)
async def submit_answer(
    request: SubmitAnswerRequest,
    orchestrator: ConversationOrchestrator = Depends(get_orchestrator),
    storage: SQLiteStorage = Depends(get_storage)
) -> NextQuestionResponse:
    """
    Submit an answer and get the next question.

    Processes the answer, extracts evidence, and generates the next question
    using adaptive difficulty adjustment.

    When the assessment is complete (is_complete=True), automatically
    triggers final scoring and gap analysis.
    """
    logger.info(
        f"Submitting answer - Session: {request.session_id}, Turn: {request.turn_id}, "
        f"Answer length: {len(request.answer)} chars"
    )

    try:
        # Validate input
        if not request.answer.strip():
            raise HTTPException(status_code=400, detail="Answer cannot be empty")

        transcript = storage.get_transcript(request.session_id)
        if not transcript:
            raise HTTPException(status_code=404, detail=f"Session not found: {request.session_id}")

        existing_turn = next(
            (turn for turn in transcript.turns if turn.turn_id == request.turn_id),
            None
        )
        if existing_turn:
            if existing_turn.candidate_answer.strip() != request.answer.strip():
                raise HTTPException(
                    status_code=409,
                    detail="This turn was already answered with different text. Refresh the assessment to continue."
                )

            logger.info(
                "Duplicate answer submit detected; returning existing session state",
                extra={"session_id": request.session_id, "turn_id": request.turn_id}
            )

            if transcript.metadata.get("finalization_pending"):
                try:
                    await orchestrator.finalize_assessment(request.session_id)
                    transcript = storage.get_transcript(request.session_id) or transcript
                    transcript.completed_at = datetime.utcnow()
                    transcript.metadata.pop("finalization_pending", None)
                    transcript.metadata.pop("pending_question", None)
                    transcript.metadata.pop("pending_skill", None)
                    transcript.metadata.pop("pending_difficulty", None)
                    storage.save_transcript(transcript)
                except Exception as e:
                    logger.error(
                        f"Retry finalization failed: {type(e).__name__}: {str(e)}",
                        exc_info=True
                    )
                    raise HTTPException(
                        status_code=500,
                        detail="Assessment finalization failed. Please retry in a moment."
                    )

                return NextQuestionResponse(
                    turn_id=request.turn_id + 1,
                    skill_name=existing_turn.skill_name,
                    question="Assessment complete!",
                    is_complete=True,
                    difficulty=None,
                    rationale="Assessment complete",
                    skill_progress=None,
                    feedback=None,
                    is_followup=False
                )

            existing_assessment = storage.get_assessment_by_session(request.session_id)
            if existing_assessment:
                return NextQuestionResponse(
                    turn_id=request.turn_id + 1,
                    skill_name=existing_turn.skill_name,
                    question="Assessment complete!",
                    is_complete=True,
                    difficulty=None,
                    rationale="Assessment complete",
                    skill_progress=None,
                    feedback=None,
                    is_followup=False
                )

            pending_question = transcript.metadata.get("pending_question")
            pending_skill = transcript.metadata.get("pending_skill") or existing_turn.skill_name
            pending_difficulty = transcript.metadata.get("pending_difficulty")
            assessment_order = transcript.metadata.get("assessment_order", [])
            current_skill_index = transcript.metadata.get("current_skill_index", 0)
            skill_turn_count = len([
                turn for turn in transcript.turns if turn.skill_name == pending_skill
            ])

            if pending_question:
                return NextQuestionResponse(
                    turn_id=request.turn_id + 1,
                    skill_name=pending_skill,
                    question=pending_question,
                    is_complete=False,
                    difficulty=pending_difficulty,
                    rationale=f"Assessing {pending_skill} at {pending_difficulty or 'competent'} level",
                    skill_progress={
                        "current_skill": current_skill_index + 1,
                        "total_skills": len(assessment_order) or current_skill_index + 1,
                        "turn_in_skill": skill_turn_count + 1
                    },
                    feedback="Recovered your saved answer. Continuing from the latest question.",
                    is_followup=pending_skill == existing_turn.skill_name
                )

            raise HTTPException(
                status_code=409,
                detail="This answer was already saved, but no next question is available. Refresh the assessment."
            )

        # Submit answer to orchestrator
        result = await orchestrator.submit_answer(
            session_id=request.session_id,
            turn_id=request.turn_id,
            answer=request.answer
        )

        logger.info(
            f"Answer processed - Session: {request.session_id}, "
            f"Next skill: {result['skill_name']}, Complete: {result['is_complete']}"
        )

        return NextQuestionResponse(
            turn_id=request.turn_id + 1,
            skill_name=result["skill_name"],
            question=result["question"] if not result["is_complete"] else "Assessment complete!",
            is_complete=result["is_complete"],
            difficulty=result.get("difficulty"),
            rationale=result.get("rationale"),
            skill_progress=result.get("skill_progress"),
            feedback=result.get("feedback"),
            is_followup=result.get("is_followup", False)
        )

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except ValueError as e:
        # Convert orchestrator ValueError (e.g., session not found) to 404
        logger.error(f"Session error: {str(e)}")
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(
            f"Unexpected error submitting answer: {type(e).__name__}: {str(e)}",
            exc_info=True
        )
        raise HTTPException(
            status_code=500,
            detail=f"Internal error processing answer: {str(e)}"
        )


@router.get("/transcript/{session_id}")
async def get_transcript(
    session_id: str,
    storage: SQLiteStorage = Depends(get_storage)
):
    """Get conversation transcript for a session."""
    transcript = storage.get_transcript(session_id)
    if not transcript:
        raise HTTPException(status_code=404, detail="Session not found")

    # Return turns as a simple list
    return {
        "session_id": session_id,
        "pending_question": transcript.metadata.get("pending_question"),
        "pending_skill": transcript.metadata.get("pending_skill"),
        "pending_difficulty": transcript.metadata.get("pending_difficulty"),
        "turns": [
            {
                "turn_id": turn.turn_id,
                "skill_name": turn.skill_name,
                "question": turn.question,
                "question_difficulty": turn.question_difficulty.value,
                "candidate_answer": turn.candidate_answer,
                "timestamp": turn.timestamp.isoformat() if turn.timestamp else None
            }
            for turn in transcript.turns
        ]
    }


@router.get("/assessment/{assessment_id}", response_model=GetAssessmentResponse)
async def get_assessment(
    assessment_id: str,
    storage: SQLiteStorage = Depends(get_storage)
) -> GetAssessmentResponse:
    """Get an assessment by ID."""
    assessment = storage.get_assessment(assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Try to get learning plan
    learning_plan = storage.get_learning_plan_by_assessment(assessment_id)

    return GetAssessmentResponse(
        assessment=assessment,
        learning_plan=learning_plan
    )


@router.get("/assessment/session/{session_id}", response_model=GetAssessmentResponse)
async def get_assessment_by_session(
    session_id: str,
    storage: SQLiteStorage = Depends(get_storage)
) -> GetAssessmentResponse:
    """Get an assessment by session ID."""
    assessment = storage.get_assessment_by_session(session_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found for this session")

    # Try to get learning plan
    learning_plan = storage.get_learning_plan_by_assessment(assessment.id)

    return GetAssessmentResponse(
        assessment=assessment,
        learning_plan=learning_plan
    )


@router.get("/assessments")
async def list_assessments(
    limit: int = 25,
    storage: SQLiteStorage = Depends(get_storage)
):
    """List recent assessments for the history view."""
    assessments = storage.list_assessments(limit=limit)
    return {
        "assessments": [
            assessment.model_dump(mode="json")
            for assessment in assessments
        ]
    }


@router.post("/resume/optimize", response_model=ResumeOptimizeResponse)
async def optimize_resume(
    request: ResumeOptimizeRequest,
    llm_client: ILLMClient = Depends(get_llm_client)
) -> ResumeOptimizeResponse:
    """Thin resume optimizer: keyword coverage, ATS-style score, and bullet rewrites."""
    if not request.resume_text.strip() or not request.jd_text.strip():
        raise HTTPException(status_code=400, detail="Resume text and job description text are required")

    jd_keywords = extract_keywords(request.jd_text)
    resume_keywords = extract_keywords(request.resume_text)

    matched_keywords = jd_keywords.intersection(resume_keywords)
    missing_keywords = sorted(jd_keywords.difference(resume_keywords))[:12]
    keyword_coverage = len(matched_keywords) / len(jd_keywords) if jd_keywords else 1.0

    sections_present = detect_resume_sections(request.resume_text)
    section_score = min(len(sections_present) / 4, 1.0)
    quantified_lines = re.findall(r"(^|\n).*(\d+%|\$\d+|\d+x|\b\d+\+?\s*(users|requests|services|apis|features|hours|ms|seconds)).*", request.resume_text, flags=re.IGNORECASE)
    quantified_score = min(len(quantified_lines) / 3, 1.0)

    ats_score = round(keyword_coverage * 60 + section_score * 25 + quantified_score * 15)

    bullet_rewrites = deterministic_bullet_rewrites(request.resume_text, missing_keywords)
    try:
        prompt = f"""
Rewrite up to two resume bullets for this job. Return strict JSON:
{{"bullet_rewrites":[{{"before":"...","after":"..."}}]}}

Job keywords to emphasize: {", ".join(missing_keywords[:8])}

Resume:
{request.resume_text[:3500]}
"""
        rewrite_data = await llm_client.generate_json(prompt, temperature=0.2, max_tokens=700)
        llm_rewrites = rewrite_data.get("bullet_rewrites", [])
        if isinstance(llm_rewrites, list) and llm_rewrites:
            bullet_rewrites = [
                BulletRewrite(
                    before=str(item.get("before", ""))[:240],
                    after=str(item.get("after", ""))[:360]
                )
                for item in llm_rewrites[:2]
                if isinstance(item, dict) and item.get("before") and item.get("after")
            ] or bullet_rewrites
    except Exception as exc:
        logger.warning(f"LLM resume rewrite failed; using deterministic fallback: {exc}")

    return ResumeOptimizeResponse(
        missing_keywords=missing_keywords,
        ats_score=max(0, min(100, ats_score)),
        bullet_rewrites=bullet_rewrites,
        sections_present=sections_present,
        keyword_coverage=round(keyword_coverage, 2)
    )


@router.get("/explain/{assessment_id}/{skill_name}")
async def explain_skill_assessment(
    assessment_id: str,
    skill_name: str,
    storage: SQLiteStorage = Depends(get_storage)
):
    """
    Get detailed explanation of a skill assessment.

    Returns the skill assessment, relevant transcript turns,
    and rubric information.
    """
    # Get assessment
    assessment = storage.get_assessment(assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Find the skill assessment
    skill_assessment = next(
        (sa for sa in assessment.skill_assessments if sa.skill_name == skill_name),
        None
    )

    if not skill_assessment:
        raise HTTPException(
            status_code=404,
            detail=f"Skill '{skill_name}' not found in assessment"
        )

    # Get transcript
    transcript = storage.get_transcript(assessment.session_id)

    # Get relevant turns
    relevant_turns = [
        turn for turn in (transcript.turns if transcript else [])
        if turn.turn_id in skill_assessment.turns_analyzed
    ] if transcript else []

    return {
        "skill_assessment": skill_assessment,
        "transcript_turns": relevant_turns,
        "evidence_highlights": skill_assessment.evidence_quotes,
        "rubric_rule": skill_assessment.rubric_rule_matched,
        "reasoning": skill_assessment.reasoning
    }


@router.post("/learning-plan/{assessment_id}")
async def generate_learning_plan(
    assessment_id: str,
    weekly_hours: int = 10,
    max_weeks: int = 12,
    plan_generator: LearningPlanGenerator = Depends(get_plan_generator),
    storage: SQLiteStorage = Depends(get_storage)
):
    """
    Generate a personalized learning plan for an assessment.

    Args:
        assessment_id: Assessment ID
        weekly_hours: Hours per week available for learning (default: 10)
        max_weeks: Maximum plan duration in weeks (default: 12)

    Returns:
        Generated learning plan with curated resources and schedule
    """
    # Get assessment
    assessment = storage.get_assessment(assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    # Check if plan already exists
    existing_plan = storage.get_learning_plan_by_assessment(assessment_id)
    if existing_plan:
        logger.info(f"Returning existing learning plan for {assessment_id}")
        return existing_plan

    # Generate new plan
    learning_plan = plan_generator.generate_plan(
        assessment=assessment,
        weekly_hour_budget=weekly_hours,
        max_weeks=max_weeks
    )

    # Save plan
    storage.save_learning_plan(learning_plan)

    logger.info(
        f"Learning plan generated and saved: {learning_plan.id}",
        extra={
            "assessment_id": assessment_id,
            "items": len(learning_plan.items),
            "weeks": learning_plan.total_weeks
        }
    )

    return learning_plan
