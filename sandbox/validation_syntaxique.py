# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import re
import sys

def validation_syntaxique(email: str) -> bool:
    pattern = r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$'
    return bool(re.fullmatch(pattern, email))

def main():
    email = sys.argv[1] if len(sys.argv) > 1 else "example@example.com"
    print(validation_syntaxique(email))

if __name__ == "__main__":
    main()