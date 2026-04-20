# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys

def generer_rapport_markdown(data):
    lignes = ["# Résumé exécutif"]

    # Top 5 IPs
    lignes.append("Les 5 IPs les plus actives sont :")
    lignes.append("| IP | Fréquence |")
    lignes.append("| --- | --- |")
    for ip, freq in data.get('top 5 IPs', []):
        lignes.append(f"| {ip} | {freq} |")

    # Top 5 URLs
    lignes.append("")
    lignes.append("Les 5 URLs les plus demandées sont :")
    lignes.append("| URL | Fréquence |")
    lignes.append("| --- | --- |")
    for url, freq in data.get('top 5 URLs', []):
        lignes.append(f"| {url} | {freq} |")

    # Répartition codes HTTP
    lignes.append("")
    lignes.append("La répartition des codes HTTP est :")
    lignes.append("| Code de statut HTTP | Fréquence |")
    lignes.append("| --- | --- |")
    for code, freq in data.get('répartition des codes HTTP', {}).items():
        lignes.append(f"| {code} | {freq} |")

    # Volume total
    lignes.append("")
    lignes.append(f"Le volume total transféré est de {data.get('volume total transféré', 0)} octets.")

    return "\n".join(lignes)

def main():
    data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {
        'top 5 IPs': [['192.168.1.1', 2]],
        'top 5 URLs': [['/', 1], ['/index.html', 1]],
        'répartition des codes HTTP': {'2xx': 2},
        'volume total transféré': 6912
    }
    print(generer_rapport_markdown(data))

if __name__ == "__main__":
    main()