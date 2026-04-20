# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///

import json
import sys

def build_dependency_graph(metrics):
    # Construire un mapping nom de fichier -> index
    index_by_file = {item['file']: idx for idx, item in enumerate(metrics)}
    # Initialiser le graphe vide
    graph = {item['file']: [] for item in metrics}

    # Pour chaque fichier, chercher ses dépendances
    for item in metrics:
        current_file = item['file']
        for imp in item['imports']:
            # Si l'import correspond à un autre fichier du projet
            if imp in index_by_file:
                dep_file = metrics[index_by_file[imp]]['file']
                # Éviter les auto-dépendances
                if dep_file != current_file:
                    graph[current_file].append(dep_file)
    return graph

def main():
    data = json.loads(sys.argv[1]) if len(sys.argv) > 1 else [
        {"file": "file1.py", "lines": 100, "functions": 5, "classes": 2, "imports": ["file2"], "complexity": 10},
        {"file": "file2.py", "lines": 50, "functions": 3, "classes": 1, "imports": ["file1"], "complexity": 5}
    ]
    result = build_dependency_graph(data)
    print(json.dumps(result))

if __name__ == "__main__":
    main()