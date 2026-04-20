"""
FORGE-0 :: Manager
Point d'entrée CLI de FORGE-0.
"""

from __future__ import annotations

import sys

from core.orchestrator import Orchestrator


def main(request: str | None = None) -> None:
    if request is None:
        if len(sys.argv) > 1:
            request = " ".join(sys.argv[1:])
        else:
            print("Usage: uv run core/manager.py <requête>")
            print('Exemple: uv run core/manager.py "calcule la suite de Fibonacci"')
            sys.exit(1)

    orchestrator = Orchestrator()
    report = orchestrator.run(request)
    print(f"\n{report.summary()}")


if __name__ == "__main__":
    main()
