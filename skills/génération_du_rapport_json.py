# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys
from collections import Counter

def compute_report(data):
    metrics = data.get("metrics", [])
    dependencies = data.get("dependencies", {})

    # Most complex files
    files_by_complexity = sorted(metrics, key=lambda x: x["complexity"], reverse=True)
    most_complex_files = [item["file"] for item in files_by_complexity[:3]]

    # Most imported modules
    all_imports = []
    for item in metrics:
        all_imports.extend(item.get("imports", []))
    counter = Counter(all_imports)
    most_imported_modules = [mod for mod, _ in counter.most_common(2)]

    # Average complexity
    complexities = [item["complexity"] for item in metrics]
    average_complexity = sum(complexities) / len(complexities) if complexities else 0.0

    # Recommendations
    recommendations = []
    for item in files_by_complexity:
        if item["complexity"] > 7:
            recommendations.append(f"Refactoriser {item['file']} pour diminuer la complexité")

    return {
        "most_complex_files": most_complex_files,
        "most_imported_modules": most_imported_modules,
        "average_complexity": average_complexity,
        "recommendations": recommendations
    }

def main():
    if len(sys.argv) > 1:
        data = json.loads(sys.argv[1])
    else:
        data = {
            "metrics": [
                {"file": "file1.py", "lines": 100, "functions": 5, "classes": 2, "imports": ["import1", "import2"], "complexity": 10},
                {"file": "file2.py", "lines": 50, "functions": 3, "classes": 1, "imports": ["import3"], "complexity": 5}
            ],
            "dependencies": {"file1.py": ["file2.py"], "file2.py": ["file1.py"]}
        }
    report = compute_report(data)
    print(json.dumps(report, ensure_ascii=False))

if __name__ == "__main__":
    main()