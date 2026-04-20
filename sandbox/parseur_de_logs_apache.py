# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import re
import sys


def parse_apache_log(line: str) -> dict:
    """
    Parse une ligne de log Apache Combined Log et extrait:
    - IP
    - code HTTP
    - URL
    - taille de la réponse
    """
    # Expression régulière pour parser le format Apache Combined Log
    pattern = r'^(\S+) - - \[.*?\] "(?:GET|POST|PUT|DELETE|HEAD|OPTIONS|PATCH) (.+?) HTTP/\d\.\d" (\d{3}) (\d+|-)'
    match = re.match(pattern, line.strip())
    
    if not match:
        # Retourne un dictionnaire vide si la ligne ne correspond pas
        return {}
    
    ip, url, status_code, size = match.groups()
    
    # Convertir le code de statut en entier
    try:
        code_http = int(status_code)
    except ValueError:
        code_http = 0
    
    # Convertir la taille en entier (0 si '-')
    try:
        taille = int(size) if size != '-' else 0
    except ValueError:
        taille = 0
    
    return {
        "IP": ip,
        "code_HTTP": code_http,
        "URL": url,
        "taille": taille
    }


def main():
    # Si un argument est fourni, l'utiliser comme ligne de log
    if len(sys.argv) > 1:
        log_line = sys.argv[1]
    else:
        # Sinon utiliser l'exemple par défaut
        log_line = '192.168.1.1 - - [01/Sep/2022:12:34:56 +0000] "GET /index.html HTTP/1.1" 200 1234'
    
    result = parse_apache_log(log_line)
    print(json.dumps(result))


if __name__ == "__main__":
    main()