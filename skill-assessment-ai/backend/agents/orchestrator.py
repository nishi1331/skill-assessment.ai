"""Conversation orchestrator - manages the assessment flow."""
from typing import Any, List, Dict, Tuple
from datetime import datetime
import hashlib

from ..models.jd import JobDescription
from ..models.resume import Resume
from ..models.conversation import Transcript, ConversationTurn, DifficultyLevel
from ..models.assessment import Assessment, SkillAssessment, Gap, ProficiencyBand
from ..scoring.scorer import DeterministicScorer
from ..skills.adjacency import SkillAdjacencyGraph
from .question_generator import AdaptiveQuestionGenerator
from .evidence_extractor import EvidenceExtractor
from ..storage.sqlite import SQLiteStorage
from ..core.config import settings
from ..core.logging import get_logger

logger = get_logger(__name__)


class ConversationOrchestrator:
    """
    Orchestrates the entire assessment conversation.

    Responsibilities:
    1. Determine which skills to assess and in what order
    2. Generate adaptive questions using QuestionGenerator
    3. Analyze answers using EvidenceExtractor
    4. Decide when to move to next skill (based on turn count and confidence)
    5. Produce final assessment using DeterministicScorer
    """

    def __init__(
        self,
        question_generator: AdaptiveQuestionGenerator,
        evidence_extractor: EvidenceExtractor,
        scorer: DeterministicScorer,
        adjacency_graph: SkillAdjacencyGraph,
        storage: SQLiteStorage
    ):
        """
        Initialize orchestrator.

        Args:
            question_generator: Question generator
            evidence_extractor: Evidence extractor
            scorer: Deterministic scorer
            adjacency_graph: Skill adjacency graph
            storage: Storage for persistence
        """
        self.question_generator = question_generator
        self.evidence_extractor = evidence_extractor
        self.scorer = scorer
        self.adjacency_graph = adjacency_graph
        self.storage = storage

    def _determine_assessment_order(
        self,
        jd: JobDescription,
        resume: Resume
    ) -> List[Tuple[str, DifficultyLevel]]:
        """
        Determine which skills to assess and starting difficulty.

        Args:
            jd: Job description
            resume: Candidate resume

        Returns:
            List of (skill_name, starting_difficulty) tuples
        """
        skills_to_assess = []

        # Combine all skills from resume
        candidate_skills = set(resume.claimed_skills + resume.inferred_skills)

        # Prioritize critical skills first
        for skill_req in jd.required_skills:
            skill_name = skill_req.skill_name

            # Determine starting difficulty based on resume
            if skill_name in candidate_skills:
                # Candidate claims this skill, start at competent
                starting_difficulty = DifficultyLevel.COMPETENT
            else:
                # Candidate doesn't claim it, start at novice
                starting_difficulty = DifficultyLevel.NOVICE

            skills_to_assess.append((skill_name, starting_difficulty))

        # Add nice-to-have skills if time permits
        for skill_req in jd.nice_to_have_skills[:3]:  # Limit to top 3
            skill_name = skill_req.skill_name
            if skill_name not in [s[0] for s in skills_to_assess]:
                starting_difficulty = (
                    DifficultyLevel.COMPETENT if skill_name in candidate_skills
                    else DifficultyLevel.NOVICE
                )
                skills_to_assess.append((skill_name, starting_difficulty))

        logger.info(
            f"Assessment order determined: {len(skills_to_assess)} skills",
            extra={"skills": [s[0] for s in skills_to_assess]}
        )

        return skills_to_assess

    async def start_assessment(
        self,
        jd: JobDescription,
        resume: Resume,
        session_id: str
    ) -> Tuple[Transcript, str]:
        """
        Start a new assessment and return the first question.

        Args:
            jd: Job description
            resume: Candidate resume
            session_id: Session identifier

        Returns:
            Tuple of (Transcript, first_question)
        """
        # Create transcript
        transcript = Transcript(
            session_id=session_id,
            jd_id=jd.id,
            resume_id=resume.id,
            turns=[],
            started_at=datetime.utcnow(),
            metadata={
                "jd_title": jd.title,
                "candidate_name": resume.candidate_name,
                "assessment_order": [],
                "jd_cached": jd.model_dump(),  # Cache JD for finalization
                "resume_cached": resume.model_dump()  # Cache resume for context in later turns
            }
        )

        # Determine assessment order
        assessment_order = self._determine_assessment_order(jd, resume)

        # Validate we have at least one skill to assess
        if not assessment_order:
            raise ValueError(
                "Cannot start assessment: Job description has no required skills or nice-to-have skills to assess"
            )

        transcript.metadata["assessment_order"] = [s[0] for s in assessment_order]
        transcript.metadata["current_skill_index"] = 0

        # Save transcript
        self.storage.save_transcript(transcript)

        # Generate first question
        first_skill, first_difficulty = assessment_order[0]

        # Get resume context for this skill
        resume_context = self._get_resume_context(resume, first_skill)

        first_question = await self.question_generator.generate_question(
            skill_name=first_skill,
            difficulty=first_difficulty,
            previous_turns=None,
            resume_context=resume_context
        )

        # Store first question in metadata so submit_answer can retrieve it
        transcript.metadata["first_question"] = first_question
        transcript.metadata["first_difficulty"] = first_difficulty.value
        transcript.metadata["pending_question"] = first_question
        transcript.metadata["pending_skill"] = first_skill
        transcript.metadata["pending_difficulty"] = first_difficulty.value
        self.storage.save_transcript(transcript)

        logger.info(
            "Assessment started",
            extra={
                "session_id": session_id,
                "first_skill": first_skill,
                "total_skills": len(assessment_order)
            }
        )

        return transcript, first_question

    async def submit_answer(
        self,
        session_id: str,
        turn_id: int,
        answer: str
    ) -> Dict[str, Any]:
        """
        Submit an answer and get the next question.

        Args:
            session_id: Session identifier
            turn_id: Current turn ID
            answer: Candidate's answer

        Returns:
            Dict with:
            - question: The next question to ask
            - is_complete: Whether the assessment is complete
            - skill_name: Skill being assessed
            - difficulty: Difficulty level
            - rationale: Why this question was asked
            - skill_progress: Progress tracking info
        """
        # Get transcript
        transcript = self.storage.get_transcript(session_id)
        if not transcript:
            raise ValueError(f"Session not found: {session_id}")

        # Get current state
        assessment_order = transcript.metadata.get("assessment_order", [])
        current_skill_index = transcript.metadata.get("current_skill_index", 0)

        if current_skill_index >= len(assessment_order):
            return {
                "question": "",
                "is_complete": True,
                "skill_name": "",
                "difficulty": None,
                "rationale": "Assessment already complete",
                "skill_progress": None
            }

        current_skill = assessment_order[current_skill_index]

        # Get previous turns for this skill
        skill_turns = [t for t in transcript.turns if t.skill_name == current_skill]

        # Get the pending question that was returned to the client on the previous call.
        # Completed turns store answered questions; the current unanswered question lives in metadata.
        if transcript.metadata.get("pending_skill") == current_skill:
            question = transcript.metadata.get("pending_question")
            difficulty_str = transcript.metadata.get("pending_difficulty", "competent")
            difficulty = DifficultyLevel(difficulty_str)
            logger.info(f"Using pending question from metadata for {current_skill}")
        elif current_skill_index == 0 and "first_question" in transcript.metadata:
            question = transcript.metadata["first_question"]
            difficulty_str = transcript.metadata.get("first_difficulty", "competent")
            difficulty = DifficultyLevel(difficulty_str)
            logger.info(f"Using first question from metadata for {current_skill}")
        else:
            logger.warning(f"No pending question found for {current_skill}, using fallback")
            question = f"Can you explain your experience with {current_skill}?"
            difficulty = DifficultyLevel.COMPETENT

        # Extract evidence from the answer
        evidence_data = await self.evidence_extractor.extract(
            question=question,
            answer=answer,
            skill_name=current_skill
        )

        # Create conversation turn
        new_turn = ConversationTurn(
            turn_id=turn_id,
            skill_name=current_skill,
            question=question,
            question_difficulty=difficulty,
            candidate_answer=answer,
            evidence_spans=evidence_data["evidence_spans"],
            behavioral_markers={
                **evidence_data["behavioral_markers"],
                "bluff_indicators": evidence_data["bluff_indicators"]
            },
            timestamp=datetime.utcnow()
        )

        # Add turn to transcript
        transcript.turns.append(new_turn)
        skill_turns.append(new_turn)

        # Check if we need a bluff follow-up
        bluff_indicators = evidence_data["bluff_indicators"]
        need_followup = (
            bluff_indicators.get("is_vague", False) or
            bluff_indicators.get("no_examples", False)
        )

        # Determine if we should continue with this skill
        should_continue = self._should_continue_skill(skill_turns)

        if need_followup and should_continue and len(skill_turns) < settings.max_turns_per_skill:
            # Generate bluff follow-up
            concern = "too vague" if bluff_indicators.get("is_vague") else "no specific examples"
            next_question = await self.question_generator.generate_bluff_followup(
                skill_name=current_skill,
                original_question=question,
                vague_answer=answer,
                concern=concern
            )
            transcript.metadata["pending_question"] = next_question
            transcript.metadata["pending_skill"] = current_skill
            transcript.metadata["pending_difficulty"] = difficulty.value

            logger.info(
                "Generated bluff follow-up",
                extra={"skill_name": current_skill, "concern": concern}
            )

        elif should_continue and len(skill_turns) < settings.max_turns_per_skill:
            # Determine next difficulty
            next_difficulty = self.question_generator.determine_next_difficulty(
                previous_turns=skill_turns,
                current_difficulty=difficulty
            )

            # Get resume context
            resume = self._get_resume_from_transcript(transcript)
            resume_context = self._get_resume_context(resume, current_skill)

            # Generate next question
            next_question = await self.question_generator.generate_question(
                skill_name=current_skill,
                difficulty=next_difficulty,
                previous_turns=skill_turns,
                resume_context=resume_context
            )
            transcript.metadata["pending_question"] = next_question
            transcript.metadata["pending_skill"] = current_skill
            transcript.metadata["pending_difficulty"] = next_difficulty.value

            logger.info(
                "Generated next question",
                extra={
                    "skill_name": current_skill,
                    "difficulty": next_difficulty.value,
                    "turn_count": len(skill_turns)
                }
            )

        else:
            # Move to next skill
            transcript.metadata["current_skill_index"] = current_skill_index + 1
            next_skill_index = current_skill_index + 1

            if next_skill_index >= len(assessment_order):
                # Assessment complete - persist the final answer, then finalize.
                # Do not report completion unless the assessment record is saved.
                transcript.metadata["finalization_pending"] = True
                transcript.metadata.pop("pending_question", None)
                transcript.metadata.pop("pending_skill", None)
                transcript.metadata.pop("pending_difficulty", None)
                self.storage.save_transcript(transcript)

                logger.info(
                    "Assessment completed, finalizing...",
                    extra={"session_id": session_id, "total_turns": len(transcript.turns)}
                )

                # Auto-finalize assessment
                try:
                    await self.finalize_assessment(session_id)
                    transcript.completed_at = datetime.utcnow()
                    transcript.metadata.pop("finalization_pending", None)
                    self.storage.save_transcript(transcript)
                    logger.info(f"Assessment auto-finalized for session: {session_id}")
                except Exception as e:
                    logger.error(f"Failed to auto-finalize assessment: {str(e)}", exc_info=True)
                    raise RuntimeError(
                        "Assessment finalization failed. Please retry after the server recovers."
                    ) from e

                return {
                    "question": "",
                    "is_complete": True,
                    "skill_name": current_skill,
                    "difficulty": None,
                    "rationale": "Assessment complete",
                    "skill_progress": None
                }

            # Start next skill
            next_skill = assessment_order[next_skill_index]
            next_difficulty = DifficultyLevel.COMPETENT  # Default starting difficulty

            resume = self._get_resume_from_transcript(transcript)
            resume_context = self._get_resume_context(resume, next_skill)

            next_question = await self.question_generator.generate_question(
                skill_name=next_skill,
                difficulty=next_difficulty,
                previous_turns=None,
                resume_context=resume_context
            )
            transcript.metadata["pending_question"] = next_question
            transcript.metadata["pending_skill"] = next_skill
            transcript.metadata["pending_difficulty"] = next_difficulty.value

            logger.info(
                f"Moving to next skill: {next_skill}",
                extra={
                    "session_id": session_id,
                    "skill_index": next_skill_index,
                    "total_skills": len(assessment_order)
                }
            )

            current_skill = next_skill

        # Save transcript
        self.storage.save_transcript(transcript)

        # Get difficulty and rationale from metadata
        pending_difficulty = transcript.metadata.get("pending_difficulty", "competent")

        # Calculate skill progress
        skill_turns_count = len([t for t in transcript.turns if t.skill_name == current_skill])
        total_skills = len(assessment_order)
        current_skill_idx = transcript.metadata.get("current_skill_index", 0)

        # Generate rationale based on context
        rationale = f"Assessing {current_skill} at {pending_difficulty} level"
        if skill_turns_count > 0:
            rationale = f"Follow-up question on {current_skill} (turn {skill_turns_count + 1})"

        # Generate feedback on the previous answer (if any)
        feedback = None
        is_followup = False
        if len(skill_turns) > 0:
            latest_turn = skill_turns[-1]
            evidence_count = len(latest_turn.evidence_spans)
            behavioral = latest_turn.behavioral_markers or {}
            bluff = behavioral.get("bluff_indicators", {})

            # Simple feedback based on evidence quality
            if bluff.get("is_vague") or bluff.get("no_examples"):
                feedback = "Could you provide more specific examples?"
            elif evidence_count >= 3:
                feedback = "Good - you covered key aspects. Let's explore further."
            elif evidence_count >= 1:
                feedback = "I see. Let me dig deeper on that."
            else:
                feedback = "Let's continue assessing this skill."

            # Check if this is a follow-up (staying on same skill)
            if skill_turns_count > 1:
                is_followup = True

        return {
            "question": next_question,
            "is_complete": False,
            "skill_name": current_skill,
            "difficulty": pending_difficulty,
            "rationale": rationale,
            "skill_progress": {
                "current_skill": current_skill_idx + 1,
                "total_skills": total_skills,
                "turn_in_skill": skill_turns_count + 1
            },
            "feedback": feedback,
            "is_followup": is_followup
        }

    async def finalize_assessment(
        self,
        session_id: str,
        jd: JobDescription | None = None
    ) -> Assessment:
        """
        Finalize assessment and produce scores.

        Args:
            session_id: Session identifier
            jd: Job description (for gap analysis). If None, retrieves from cached metadata.

        Returns:
            Complete Assessment object
        """
        # Get transcript
        transcript = self.storage.get_transcript(session_id)
        if not transcript:
            raise ValueError(f"Session not found: {session_id}")

        # Reconstruct JD from metadata if not provided
        if jd is None:
            jd_cached = transcript.metadata.get("jd_cached")
            if jd_cached:
                jd = JobDescription(**jd_cached)
            else:
                raise ValueError(f"No JD cached in transcript metadata for session: {session_id}")

        # Group turns by skill
        turns_by_skill: Dict[str, List[ConversationTurn]] = {}
        for turn in transcript.turns:
            if turn.skill_name not in turns_by_skill:
                turns_by_skill[turn.skill_name] = []
            turns_by_skill[turn.skill_name].append(turn)

        # Score each skill
        skill_assessments: List[SkillAssessment] = []
        for skill_name, turns in turns_by_skill.items():
            assessment = self.scorer.score_skill(skill_name, turns)
            skill_assessments.append(assessment)

        # Identify gaps
        gaps = self._identify_gaps(jd, skill_assessments)

        # Calculate overall match score
        overall_score = self._calculate_overall_match(jd, skill_assessments)

        # Create assessment
        assessment_id = f"assess_{hashlib.md5(session_id.encode()).hexdigest()[:12]}"
        assessment = Assessment(
            id=assessment_id,
            session_id=session_id,
            jd_id=transcript.jd_id,
            resume_id=transcript.resume_id,
            skill_assessments=skill_assessments,
            gaps=gaps,
            overall_match_score=overall_score,
            created_at=datetime.utcnow()
        )

        # Save assessment
        self.storage.save_assessment(assessment)

        logger.info(
            "Assessment finalized",
            extra={
                "assessment_id": assessment_id,
                "skills_assessed": len(skill_assessments),
                "gaps": len(gaps),
                "overall_score": overall_score
            }
        )

        return assessment

    def _should_continue_skill(self, skill_turns: List[ConversationTurn]) -> bool:
        """Determine if we should continue assessing this skill."""
        # Minimum turns
        if len(skill_turns) < settings.min_turns_per_skill:
            return True

        # Maximum turns
        if len(skill_turns) >= settings.max_turns_per_skill:
            return False

        # Check consistency - if answers are very consistent, we can stop early
        if len(skill_turns) >= 3:
            specificities = [
                t.behavioral_markers.get("specificity", 0.5)
                for t in skill_turns[-3:]
            ]
            # If variance is low, we have enough data
            variance = sum((s - sum(specificities) / len(specificities)) ** 2 for s in specificities) / len(specificities)
            if variance < 0.05:  # Very consistent
                return False

        return True

    def _get_resume_context(self, resume: Resume, skill_name: str) -> str:
        """Extract relevant context from resume for a skill."""
        context_parts = []

        # Check if skill is claimed
        if skill_name in resume.claimed_skills:
            context_parts.append(f"Resume lists {skill_name} as a claimed skill")

        # Check experiences
        for exp in resume.experiences:
            if skill_name in exp.skills_mentioned:
                context_parts.append(
                    f"Used {skill_name} at {exp.company} as {exp.title}"
                )

        return "; ".join(context_parts) if context_parts else f"No specific {skill_name} experience mentioned in resume"

    def _get_resume_from_transcript(self, transcript: Transcript) -> Resume:
        """Reconstruct resume from transcript metadata."""
        resume_cached = transcript.metadata.get("resume_cached")
        if resume_cached:
            return Resume(**resume_cached)
        else:
            # Fallback to minimal resume if not cached (shouldn't happen)
            logger.warning(f"Resume not cached in transcript metadata for session: {transcript.session_id}")
            return Resume(
                id=transcript.resume_id,
                raw_text="",
                claimed_skills=[],
                experiences=[]
            )

    def _identify_gaps(
        self,
        jd: JobDescription,
        skill_assessments: List[SkillAssessment]
    ) -> List[Gap]:
        """Identify skill gaps between JD requirements and assessment results."""
        gaps = []

        # Create a map of assessed skills
        assessed_map = {sa.skill_name: sa for sa in skill_assessments}

        # Check each required skill
        for skill_req in jd.required_skills:
            skill_name = skill_req.skill_name
            target_band = self._parse_proficiency_band(skill_req.target_proficiency)

            # Get assessed band
            if skill_name in assessed_map:
                assessed = assessed_map[skill_name]
                current_band = assessed.assessed_band

                # Calculate gap
                band_order = [
                    ProficiencyBand.NOVICE,
                    ProficiencyBand.ADVANCED_BEGINNER,
                    ProficiencyBand.COMPETENT,
                    ProficiencyBand.PROFICIENT,
                    ProficiencyBand.EXPERT
                ]

                current_level = band_order.index(current_band)
                target_level = band_order.index(target_band)
                gap_size = target_level - current_level

                if gap_size > 0:
                    # There's a gap
                    gaps.append(Gap(
                        skill_name=skill_name,
                        required_band=target_band,
                        current_band=current_band,
                        gap_size=gap_size,
                        importance=skill_req.importance,
                        is_adjacent=self._is_skill_adjacent(skill_name, assessed_map)
                    ))
            else:
                # Skill not assessed, assume novice
                gap_size = self._get_band_level(target_band)
                gaps.append(Gap(
                    skill_name=skill_name,
                    required_band=target_band,
                    current_band=ProficiencyBand.NOVICE,
                    gap_size=gap_size,
                    importance=skill_req.importance,
                    is_adjacent=self._is_skill_adjacent(skill_name, assessed_map)
                ))

        return gaps

    def _parse_proficiency_band(self, band_str: str) -> ProficiencyBand:
        """Parse proficiency band from string."""
        band_str_lower = band_str.lower().replace(" ", "_")
        try:
            return ProficiencyBand(band_str_lower)
        except ValueError:
            # Default to competent
            return ProficiencyBand.COMPETENT

    def _get_band_level(self, band: ProficiencyBand) -> int:
        """Get numeric level of a band (0-4)."""
        band_order = [
            ProficiencyBand.NOVICE,
            ProficiencyBand.ADVANCED_BEGINNER,
            ProficiencyBand.COMPETENT,
            ProficiencyBand.PROFICIENT,
            ProficiencyBand.EXPERT
        ]
        return band_order.index(band)

    def _is_skill_adjacent(
        self,
        target_skill: str,
        assessed_skills: Dict[str, SkillAssessment]
    ) -> bool:
        """Check if target skill is adjacent to any known skill."""
        # Get list of skills the candidate knows (competent+)
        known_skills = [
            skill_name for skill_name, assessment in assessed_skills.items()
            if assessment.assessed_band in [
                ProficiencyBand.COMPETENT,
                ProficiencyBand.PROFICIENT,
                ProficiencyBand.EXPERT
            ]
        ]

        return self.adjacency_graph.can_learn(target_skill, known_skills)

    def _calculate_overall_match(
        self,
        jd: JobDescription,
        skill_assessments: List[SkillAssessment]
    ) -> float:
        """Calculate overall match score (0-100)."""
        if not jd.required_skills:
            return 0.0

        assessed_map = {sa.skill_name: sa for sa in skill_assessments}

        total_score = 0.0
        total_weight = 0.0

        for skill_req in jd.required_skills:
            # Weight by importance
            weight = {
                "critical": 3.0,
                "important": 2.0,
                "preferred": 1.0
            }.get(skill_req.importance.value, 1.0)

            if skill_req.skill_name in assessed_map:
                assessment = assessed_map[skill_req.skill_name]
                target_band = self._parse_proficiency_band(skill_req.target_proficiency)

                # Score based on how close we are to target
                current_level = self._get_band_level(assessment.assessed_band)
                target_level = self._get_band_level(target_band)

                # 100 points if at or above target, scaled down if below
                if current_level >= target_level:
                    score = 100.0 * assessment.confidence
                else:
                    score = (current_level / target_level) * 100.0 * assessment.confidence

                total_score += score * weight
            else:
                # Not assessed, assume 0
                total_score += 0.0 * weight

            total_weight += weight

        return total_score / total_weight if total_weight > 0 else 0.0
