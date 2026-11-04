"""Collect reproducibility metadata directly from the local Windows and Ollama installation."""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from config import CRITIC_MODEL, CRITIC_TEMPERATURE, GENERATOR_MODEL, GENERATOR_TEMPERATURE, REFINER_MODEL, REFINER_TEMPERATURE


def run(command: list[str]) -> dict[str, object]:
    completed = subprocess.run(command, text=True, capture_output=True, check=False)
    return {
        "command": command,
        "returncode": completed.returncode,
        "stdout": completed.stdout.strip(),
        "stderr": completed.stderr.strip(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    powershell = ["powershell", "-NoProfile", "-Command"]
    payload = {
        "captured_at_utc": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "roles": {
            "generator": {"model": GENERATOR_MODEL, "temperature": GENERATOR_TEMPERATURE},
            "critic": {"model": CRITIC_MODEL, "temperature": CRITIC_TEMPERATURE},
            "refiner": {"model": REFINER_MODEL, "temperature": REFINER_TEMPERATURE},
        },
        "ollama_version": run(["ollama", "--version"]),
        "ollama_list": run(["ollama", "list"]),
        "generator_show": run(["ollama", "show", GENERATOR_MODEL]),
        "critic_show": run(["ollama", "show", CRITIC_MODEL]),
        "refiner_show": run(["ollama", "show", REFINER_MODEL]),
        "computer_system": run(powershell + ["Get-CimInstance Win32_ComputerSystem | ConvertTo-Json -Compress"]),
        "processor": run(powershell + ["Get-CimInstance Win32_Processor | ConvertTo-Json -Compress"]),
        "video_controller": run(powershell + ["Get-CimInstance Win32_VideoController | ConvertTo-Json -Compress"]),
        "operating_system": run(powershell + ["Get-CimInstance Win32_OperatingSystem | ConvertTo-Json -Compress"]),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(args.out)


if __name__ == "__main__":
    main()
