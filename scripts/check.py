"""Lance toutes les vérifications : uv run scripts/check.py [python|web]"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
CHECKS = {
    "python": [
        ["ruff", "check", "."],
        ["ruff", "format", "--check", "."],
        ["mypy"],
        ["pytest", "-q"],
    ],
    "web": [["npm", "run", "lint"], ["npm", "run", "typecheck"], ["npm", "test"]],
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    failed = []
    for group in sys.argv[1:] or CHECKS:
        for command in CHECKS[group]:
            print(f"\n> {' '.join(command)}", flush=True)
            program = shutil.which(command[0]) or command[0]
            cwd = ROOT / "web" if group == "web" else ROOT
            if subprocess.run([program, *command[1:]], cwd=cwd).returncode:  # noqa: S603
                failed.append(" ".join(command))
    print(f"\nÉchecs : {', '.join(failed)}" if failed else "\nTout passe.")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
