# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import sys
import json

def main():
    data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {"results": "Résultats"}
    
    results = data.get("results", "Résultats")
    
    print("Rapport détaillé")

if __name__ == "__main__":
    main()