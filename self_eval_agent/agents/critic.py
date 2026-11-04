import json
from typing import Callable

from config import CRITIC_MODEL, CRITIC_TEMPERATURE, QUALITY_THRESHOLD
from utils.logger import Logger
from utils.ollama_client import OllamaClient, RunCancelled
from utils.scorer import (
    SCORE_FIELDS,
    CritiqueResult,
    meets_quality_threshold,
    parse_critique_json,
    parse_feedback_json,
)


class CriticAgent:
    def __init__(self, model: str | None = None) -> None:
        self.client = OllamaClient()
        self.logger = Logger()
        self.model = model or CRITIC_MODEL

    @staticmethod
    def _needs_feedback_recovery(critique: CritiqueResult) -> bool:
        """Ask again only when an imperfect evaluation omitted actionable feedback."""
        has_imperfect_dimension = any(
            float(getattr(critique, field)) < 10.0 for field in SCORE_FIELDS
        )
        return has_imperfect_dimension and (
            not critique.issues_found or not critique.suggestions
        )

    def _recover_concrete_feedback(
        self,
        user_query: str,
        response: str,
        critique: CritiqueResult,
        should_cancel: Callable[[], bool] | None,
    ) -> tuple[list[str], list[str]]:
        """Recover omitted feedback by examining answer content, never score labels."""
        prompt = {
            "original_query": user_query,
            "response_to_evaluate": response,
            "already_assigned_scores": {
                field: getattr(critique, field) for field in SCORE_FIELDS
            },
            "required_output": {
                "issues_found": (
                    "a list of concrete problems in the response. Identify the exact false claim, "
                    "missing requested requirement, contradiction, unsupported statement, or formatting flaw."
                ),
                "suggestions": (
                    "a list of direct edits that resolve the corresponding problems in the response."
                ),
            },
        }
        raw_text = self.client.chat(
            model=self.model,
            temperature=CRITIC_TEMPERATURE,
            role="critic_feedback_recovery",
            should_cancel=should_cancel,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Return valid JSON only with issues_found and suggestions arrays. Analyze the actual "
                        "response text. Do not mention scores, ratings, the critic, or vague phrases such as "
                        "'improve clarity' or 'room for improvement'. Each item must be specific to content "
                        "in the response."
                    ),
                },
                {"role": "user", "content": json.dumps(prompt, indent=2)},
            ],
        )
        return parse_feedback_json(raw_text)

    def critique(
        self,
        user_query: str,
        response: str,
        should_cancel: Callable[[], bool] | None = None,
    ) -> CritiqueResult:
        self.logger.log_step("CriticAgent.critique")
        prompt = {
            "original_query": user_query,
            "response_to_evaluate": response,
            "scoring_dimensions": {
                "accuracy_score": "factual correctness",
                "consistency_score": "logical consistency, no contradictions",
                "completeness_score": "does it fully answer the query",
                "clarity_score": "easy to understand",
                "hallucination_score": (
                    "factual grounding: 10 = no concrete unsupported claims; "
                    "7-9 = minor uncertainty; 4-6 = multiple doubtful claims; "
                    "1-3 = mostly unsupported claims; 0 = every major claim is fabricated."
                ),
            },
            "required_output": {
                "accuracy_score": "number from 0 to 10",
                "consistency_score": "number from 0 to 10",
                "completeness_score": "number from 0 to 10",
                "clarity_score": "number from 0 to 10",
                "hallucination_score": "number from 0 to 10",
                "issues_found": (
                    "list of specific problems in this response. State the exact inaccurate claim, missing "
                    "requirement, contradiction, unsupported statement, or formatting flaw. Do not mention scores. "
                    "Use [] only when the response is perfect; never use strings such as None or N/A."
                ),
                "suggestions": (
                    "list of direct, response-specific changes that fix the corresponding issues. Do not mention "
                    "scores. Use [] only when no changes are needed; never use strings such as None or N/A."
                ),
                "overall_score": "average of the five dimension scores; Python recalculates it before display",
                "refinement_needed": f"true if the average of the five scores is below {QUALITY_THRESHOLD}",
            },
            "presentation_quality": {
                "readability": "is the response clean and easy to scan",
                "formatting": "does it avoid markdown clutter and decorative formatting",
                "directness": "does it avoid filler and unnecessary follow-up questions",
                "structure": "is it elegant, concise, and properly organized",
            },
        }
        raw_text = ""
        try:
            raw_text = self.client.chat(
                model=self.model,
                temperature=CRITIC_TEMPERATURE,
                role="critic",
                should_cancel=should_cancel,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a strict and impartial AI critic. Your job is to "
                            "evaluate an AI-generated response against the original query. "
                            "You must be thorough, unbiased, and precise. Always respond "
                            "with valid JSON only - no explanation, no markdown. Use every "
                            "required score key exactly once. Score hallucination from factual "
                            "grounding, not from writing style or lack of citations. Feedback must be based "
                            "on the actual answer text, not derived from score names or numbers. For every "
                            "scoring dimension below 10, include a concrete answer-specific reason in "
                            "issues_found and a matching, answer-specific improvement in suggestions. Return "
                            "empty feedback lists only when every dimension is 10."
                        ),
                    },
                    {"role": "user", "content": json.dumps(prompt, indent=2)},
                ],
            )
        except RunCancelled:
            raise
        except Exception as exc:
            self.logger.log_warning(f"Critic model call failed: {exc}")

        critique = parse_critique_json(raw_text)
        if self._needs_feedback_recovery(critique):
            try:
                issues, suggestions = self._recover_concrete_feedback(
                    user_query,
                    response,
                    critique,
                    should_cancel,
                )
                if not critique.issues_found:
                    critique.issues_found = issues
                if not critique.suggestions:
                    critique.suggestions = suggestions
            except RunCancelled:
                raise
            except Exception as exc:
                self.logger.log_warning(f"Critic feedback recovery failed: {exc}")
        # Hallucination is a normal 0-10 dimension in the same average as the other scores.
        critique.refinement_needed = not meets_quality_threshold(critique, QUALITY_THRESHOLD)
        self.logger.log_score(critique.model_dump())
        return critique
