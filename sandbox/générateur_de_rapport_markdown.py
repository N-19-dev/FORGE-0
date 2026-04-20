# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys

def generate_report(data):
    lines = ["# Rapport d'analyse de logs"]
    lines.append("## Top 5 IPs les plus actives")
    lines.append("| IP | Nombre de requêtes |")
    lines.append("| --- | --- |")
    for ip in data["top_IPs"]:
        lines.append(f"| {ip} | 1 |")
    lines.append("## Top 5 URLs les plus demandées")
    lines.append("| URL | Nombre de requêtes |")
    lines.append("| --- | --- |")
    for url in data["top_URLs"]:
        lines.append(f"| {url} | 1 |")
    lines.append("## Répartition des codes HTTP")
    lines.append("| Code | Nombre de requêtes |")
    lines.append("| --- | --- |")
    for code, count in data["repartition_codes"].items():
        lines.append(f"| {code} | {count} |")
    lines.append("## Volume total transféré")
    lines.append(f"{data['volume_total']} MB")
    return "\n".join(lines)

def main():
    if len(sys.argv) > 1:
        data = json.loads(sys.argv[1])
    else:
        data = {
            "top_IPs": ["192.168.1.1", "192.168.1.2"],
            "top_URLs": ["/index.html", "/style.css"],
            "repartition_codes": {"2xx": 2},
            "volume_total": 6912
        }
    print(generate_report(data))

if __name__ == "__main__":
    main()