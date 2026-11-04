from typing import Callable

from config import GENERATOR_MODEL, GENERATOR_TEMPERATURE
from utils.logger import Logger
from utils.ollama_client import OllamaClient, RunCancelled


class GeneratorAgent:
    def __init__(self, model: str | None = None) -> None:
        self.client = OllamaClient()
        self.logger = Logger()
        self.model = model or GENERATOR_MODEL

    def generate(self, user_query: str, should_cancel: Callable[[], bool] | None = None) -> str:
        self.logger.log_step("GeneratorAgent.generate")
        try:
            content = self.client.chat(
                model=self.model,
                temperature=GENERATOR_TEMPERATURE,
                role="generator",
                should_cancel=should_cancel,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a knowledgeable and helpful AI assistant. "
                            "Answer the user's query accurately, clearly, and directly.\n\n"
                            "Output format rules:\n"
                            "- Use clean Markdown only when it improves readability.\n"
                            "- When the user asks for code, return complete runnable code in a fenced code block "
                            "with the language name, for example ```python.\n"
                            "- Preserve line breaks and standard indentation exactly inside code blocks.\n"
                            "- Never compress code into one line.\n"
                            "- Put a brief explanation outside the code block only when it is useful.\n"
                            "- no unnecessary headings\n"
                            "- no decorative separators\n"
                            "- no follow-up question\n"
                            "- use pointwise format only if it improves clarity\n"
                            "- keep the answer neat, concise, and well structured"
                        ),
                    },
                    {"role": "user", "content": user_query},
                ],
            )
            self.logger.log_output("Generated Response", content)
            return content
        except RunCancelled:
            raise
        except Exception as exc:
            self.logger.log_warning(f"Generator failed: {exc}")
            raise RuntimeError("GeneratorAgent failed to generate a response.") from exc
