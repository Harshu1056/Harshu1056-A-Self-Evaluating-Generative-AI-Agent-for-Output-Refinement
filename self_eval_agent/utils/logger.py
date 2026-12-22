from colorama import Fore, Style, init

init(autoreset=True)


class Logger:
    @staticmethod
    def _safe_text(value: object) -> str:
        text = str(value)
        return text.encode("cp1252", errors="replace").decode("cp1252")

    def log_step(self, step_name: str) -> None:
        print(f"{Style.BRIGHT}{Fore.CYAN}{self._safe_text(step_name)}")

    def log_output(self, label: str, content: str) -> None:
        print(f"{Fore.YELLOW}{self._safe_text(label)}")
        print(f"{Fore.WHITE}{self._safe_text(content)}")

    def log_score(self, scores: dict) -> None:
        for key, value in scores.items():
            print(f"{Fore.GREEN}{self._safe_text(key)}: {self._safe_text(value)}")

    def log_warning(self, msg: str) -> None:
        print(f"{Fore.RED}{self._safe_text(msg)}")

    def log_success(self, msg: str) -> None:
        print(f"{Style.BRIGHT}{Fore.GREEN}{self._safe_text(msg)}")
