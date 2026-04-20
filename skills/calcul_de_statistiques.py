# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
from collections import Counter

def main():
    data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else [
        {"IP": "192.168.1.1", "code": 200, "URL": "/index.html", "taille": 1234},
        {"IP": "192.168.1.2", "code": 200, "URL": "/style.css", "taille": 5678}
    ]
    
    ip_counts = Counter()
    url_counts = Counter()
    codes = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0}
    volume_total = 0
    
    for entry in data:
        ip_counts[entry["IP"]] += 1
        url_counts[entry["URL"]] += 1
        code = entry["code"]
        if 200 <= code < 300:
            codes["2xx"] += 1
        elif 300 <= code < 400:
            codes["3xx"] += 1
        elif 400 <= code < 500:
            codes["4xx"] += 1
        elif 500 <= code < 600:
            codes["5xx"] += 1
        volume_total += entry["taille"]
    
    top_ips = [ip for ip, _ in ip_counts.most_common(5)]
    top_urls = [url for url, _ in url_counts.most_common(5)]
    
    repartition = {k: v for k, v in codes.items() if v > 0}
    
    result = {
        "top_IPs": top_ips,
        "top_URLs": top_urls,
        "repartition_codes": repartition,
        "volume_total": volume_total
    }
    
    print(json.dumps(result))

if __name__ == "__main__":
    main()