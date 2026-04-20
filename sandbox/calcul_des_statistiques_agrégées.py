# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
from collections import Counter

def main():
    # Lecture de l'input avec fallback
    if len(sys.argv) > 1:
        data = json.loads(sys.argv[1])
    else:
        data = [
            {'IP': '192.168.1.1', 'code de statut HTTP': 200, 'URL demandée': '/', 'taille de la réponse': 1234},
            {'IP': '192.168.1.1', 'code de statut HTTP': 200, 'URL demandée': '/index.html', 'taille de la réponse': 5678}
        ]

    # Filtrage des entrées complètes
    valid_entries = [
        entry for entry in data
        if entry.get('IP') and entry.get('code de statut HTTP') and entry.get('URL demandée') and entry.get('taille de la réponse') is not None
    ]

    # Top 5 IPs
    ip_counts = Counter(entry['IP'] for entry in valid_entries)
    top_ips = ip_counts.most_common(5)

    # Top 5 URLs
    url_counts = Counter(entry['URL demandée'] for entry in valid_entries)
    top_urls = url_counts.most_common(5)

    # Répartition des codes HTTP
    status_counts = {'2xx': 0, '3xx': 0, '4xx': 0, '5xx': 0}
    for entry in valid_entries:
        code = entry['code de statut HTTP']
        if 200 <= code < 300:
            status_counts['2xx'] += 1
        elif 300 <= code < 400:
            status_counts['3xx'] += 1
        elif 400 <= code < 500:
            status_counts['4xx'] += 1
        elif 500 <= code < 600:
            status_counts['5xx'] += 1

    # Suppression des catégories à 0
    status_counts = {k: v for k, v in status_counts.items() if v > 0}

    # Volume total transféré
    total_volume = sum(entry['taille de la réponse'] for entry in valid_entries)

    # Construction du résultat
    result = {
        'top 5 IPs': [[ip, count] for ip, count in top_ips],
        'top 5 URLs': [[url, count] for url, count in top_urls],
        'répartition des codes HTTP': status_counts,
        'volume total transféré': total_volume
    }

    print(result)

if __name__ == "__main__":
    main()