"""Adaptive question generation for skill assessment."""
from typing import List, Dict, Any
from ..llm.client import ILLMClient
from ..extraction.prompt_loader import PromptLoader
from ..models.conversation import ConversationTurn, DifficultyLevel
from ..core.logging import get_logger

logger = get_logger(__name__)


class AdaptiveQuestionGenerator:
    """Generates adaptive questions based on candidate performance."""

    def __init__(self, llm_client: ILLMClient):
        """
        Initialize question generator.

        Args:
            llm_client: LLM client for generation
        """
        self.llm_client = llm_client
        self.prompt_loader = PromptLoader()

    async def generate_question(
        self,
        skill_name: str,
        difficulty: DifficultyLevel,
        previous_turns: List[ConversationTurn] | None = None,
        resume_context: str | None = None
    ) -> str:
        """
        Generate an adaptive question for a skill.

        Args:
            skill_name: Skill to assess
            difficulty: Desired difficulty level
            previous_turns: Previous conversation turns for this skill
            resume_context: Relevant context from resume

        Returns:
            Generated question text
        """
        logger.info(
            "Generating question",
            extra={
                "skill_name": skill_name,
                "difficulty": difficulty.value,
                "previous_turns_count": len(previous_turns) if previous_turns else 0
            }
        )

        # Build context from previous turns
        previous_answers = []
        if previous_turns:
            for turn in previous_turns:
                previous_answers.append({
                    "question": turn.question,
                    "answer": turn.candidate_answer,
                    "difficulty": turn.question_difficulty.value
                })

        # Format previous answers for prompt
        previous_answers_text = "\n".join([
            f"Q ({ans['difficulty']}): {ans['question']}\nA: {ans['answer']}"
            for ans in previous_answers
        ]) if previous_answers else "None"

        # Current estimate based on previous performance
        current_estimate = self._estimate_current_level(previous_turns) if previous_turns else "unknown"

        # Format prompt
        prompt = self.prompt_loader.format(
            "question_generation",
            skill_name=skill_name,
            difficulty=difficulty.value,
            previous_answers=previous_answers_text,
            current_estimate=current_estimate,
            resume_context=resume_context or "No specific context from resume"
        )

        # Generate question
        try:
            question = await self.llm_client.generate(prompt, temperature=0.8)
            question = question.strip()

            logger.info(
                "Question generated",
                extra={
                    "skill_name": skill_name,
                    "difficulty": difficulty.value,
                    "question_length": len(question)
                }
            )

            return question

        except Exception as e:
            logger.error(f"Failed to generate question: {str(e)}")
            # Return a fallback question
            return f"Can you explain your experience with {skill_name}?"

    async def generate_bluff_followup(
        self,
        skill_name: str,
        original_question: str,
        vague_answer: str,
        concern: str
    ) -> str:
        """
        Generate a follow-up question when bluffing is suspected.

        Args:
            skill_name: Skill being assessed
            original_question: The question that received a vague answer
            vague_answer: The candidate's vague answer
            concern: What concern was detected (e.g., "too vague", "no examples")

        Returns:
            Follow-up question text
        """
        logger.info(
            "Generating bluff follow-up",
            extra={
                "skill_name": skill_name,
                "concern": concern
            }
        )

        # Format prompt
        prompt = self.prompt_loader.format(
            "bluff_detection",
            skill_name=skill_name,
            question=original_question,
            answer=vague_answer,
            concern=concern
        )

        # Generate follow-up
        try:
            followup = await self.llm_client.generate(prompt, temperature=0.7)
            followup = followup.strip()

            logger.info(
                "Bluff follow-up generated",
                extra={"skill_name": skill_name}
            )

            return followup

        except Exception as e:
            logger.error(f"Failed to generate bluff follow-up: {str(e)}")
            return f"Can you provide a specific example from your experience with {skill_name}?"

    def _estimate_current_level(
        self,
        previous_turns: List[ConversationTurn]
    ) -> str:
        """
        Estimate current proficiency level based on previous turns.

        Args:
            previous_turns: Previous conversation turns

        Returns:
            Estimated level as string
        """
        if not previous_turns:
            return "unknown"

        # Average behavioral markers
        specificity_scores = []
        trade_off_scores = []

        for turn in previous_turns:
            markers = turn.behavioral_markers
            specificity_scores.append(markers.get("specificity", 0.5))
            trade_off_scores.append(markers.get("trade_off_awareness", 0.5))

        avg_specificity = sum(specificity_scores) / len(specificity_scores)
        avg_trade_offs = sum(trade_off_scores) / len(trade_off_scores)

        overall = (avg_specificity + avg_trade_offs) / 2

        if overall < 0.3:
            return "novice"
        elif overall < 0.5:
            return "advanced_beginner"
        elif overall < 0.7:
            return "competent"
        elif overall < 0.85:
            return "proficient"
        else:
            return "expert"

    def determine_next_difficulty(
        self,
        previous_turns: List[ConversationTurn],
        current_difficulty: DifficultyLevel
    ) -> DifficultyLevel:
        """
        Determine the next difficulty level based on performance.

        Args:
            previous_turns: Previous turns for this skill
            current_difficulty: Current difficulty level

        Returns:
            Next difficulty level (escalate, maintain, or de-escalate)
        """
        if not previous_turns:
            return current_difficulty

        # Get the last turn
        last_turn = previous_turns[-1]
        markers = last_turn.behavioral_markers

        # Check if candidate performed well
        avg_score = (
            markers.get("specificity", 0.5) +
            markers.get("trade_off_awareness", 0.5) +
            markers.get("failure_mode_recognition", 0.5)
        ) / 3

        # Escalate if performing well (> 0.7)
        if avg_score > 0.7:
            return self._escalate_difficulty(current_difficulty)

        # De-escalate if performing poorly (< 0.4)
        elif avg_score < 0.4:
            return self._deescalate_difficulty(current_difficulty)

        # Maintain difficulty
        else:
            return current_difficulty

    def _escalate_difficulty(self, current: DifficultyLevel) -> DifficultyLevel:
        """Escalate difficulty level."""
        difficulty_order = [
            DifficultyLevel.NOVICE,
            DifficultyLevel.ADVANCED_BEGINNER,
            DifficultyLevel.COMPETENT,
            DifficultyLevel.PROFICIENT,
            DifficultyLevel.EXPERT
        ]

        current_idx = difficulty_order.index(current)
        next_idx = min(current_idx + 1, len(difficulty_order) - 1)
        return difficulty_order[next_idx]

    def _deescalate_difficulty(self, current: DifficultyLevel) -> DifficultyLevel:
        """De-escalate difficulty level."""
        difficulty_order = [
            DifficultyLevel.NOVICE,
            DifficultyLevel.ADVANCED_BEGINNER,
            DifficultyLevel.COMPETENT,
            DifficultyLevel.PROFICIENT,
            DifficultyLevel.EXPERT
        ]

        current_idx = difficulty_order.index(current)
        next_idx = max(current_idx - 1, 0)
        return difficulty_order[next_idx]
