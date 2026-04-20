# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
from typing import List

def synthese_validation(steps: List[bool]) -> bool:
    """Synthétise les résultats des étapes pour déterminer la validité globale."""
    return all(steps)

def main() -> int:
    try:
        data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else [True, True, True]
    except json.JSONDecodeError:
        data = [True, True, True]
    valid = synthese_validation(data)
    print(str(valid))
    return 0

if __name__ == "__main__":
    exit(main())