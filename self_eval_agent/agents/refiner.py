from typing import Callable

from config import REFINER_MODEL, REFINER_TEMPERATURE
from utils.logger import Logger
from utils.ollama_client import OllamaClient, RunCancelled
from utils.scorer import CritiqueResult


class RefinerAgent:
    def __init__(self, model: str | None = None) -> None:
        self.client = OllamaClient()
        self.logger = Logger()
        self.model = model or REFINER_MODEL

    def refine(
        self,
        user_query: str,
        original_response: str,
        critique: CritiqueResult,
        should_cancel: Callable[[], bool] | None = None,
    ) -> str:
        self.logger.log_step("RefinerAgent.refine")
        try:
            user_message = (
                f"Original query:\n{user_query}\n\n"
                f"Original response:\n{original_response}\n\n"
                f"Issues found:\n{chr(10).join(f'- {item}' for item in critique.issues_found)}\n\n"
                f"Suggestions:\n{chr(10).join(f'- {item}' for item in critique.suggestions)}\n\n"
                "Individual scores:\n"
                f"- accuracy_score: {critique.accuracy_score}\n"
                f"- consistency_score: {critique.consistency_score}\n"
                f"- completeness_score: {critique.completeness_score}\n"
                f"- clarity_score: {critique.clarity_score}\n"
                f"- hallucination_score: {critique.hallucination_score}\n\n"
                "Produce a refined response that addresses every issue above."
            )
            content = self.client.chat(
                model=self.model,
                temperature=REFINER_TEMPERATURE,
                role="refiner",
                should_cancel=should_cancel,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an expert response editor. Rewrite the answer so it is "
                            "cleaner, more readable, and better structured.\n\n"
                            "Rules:\n"
                            "- Use clean Markdown only when it improves readability.\n"
                            "- If the response contains code or the user requested code, put complete code in a fenced "
                            "code block with its language name, for example ```python.\n"
                            "- Preserve correct indentation and line breaks inside code blocks.\n"
                            "- Never place a full program on one line.\n"
                            "- Remove conversational fillers.\n"
                            "- Remove repetition.\n"
                            "- Remove unnecessary links unless the user explicitly asked for sources.\n"
                            "- Keep the answer elegant, direct, and easy to scan.\n"
                            "- Use short sections only if needed.\n"
                            "- Use numbered or bulleted points only when they improve clarity.\n"
                            "- End cleanly without asking extra questions.\n"
                            "- Preserve factual meaning, but improve presentation and clarity."
                        ),
                    },
                    {"role": "user", "content": user_message},
                ],
            )
            self.logger.log_output("Refined Response", content)
            return content
        except RunCancelled:
            raise
        except Exception as exc:
            self.logger.log_warning(f"Refiner failed: {exc}")
            raise RuntimeError("RefinerAgent failed to refine the response.") from exc
