# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "ast>=0.0",
# ]
# ///

import ast
import os
import sys
import json


def extract_metrics(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        source = f.read()

    tree = ast.parse(source, filename=file_path)

    lines = len(source.splitlines())
    functions = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree))
    classes = sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree))

    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.add(node.module.split('.')[0])

    complexity = 1
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While, ast.For, ast.AsyncFor)):
            complexity += 1
        elif isinstance(node, ast.ExceptHandler):
            complexity += 1
        elif isinstance(node, ast.BoolOp):
            complexity += len(node.values) - 1

    return {
        'file': os.path.basename(file_path),
        'lines': lines,
        'functions': functions,
        'classes': classes,
        'imports': sorted(imports),
        'complexity': complexity
    }


def main():
    if len(sys.argv) > 1:
        folder_path = sys.argv[1]
    else:
        folder_path = '/path/to/project'

    results = []
    if os.path.isdir(folder_path):
        for fname in os.listdir(folder_path):
            if fname.endswith('.py'):
                full_path = os.path.join(folder_path, fname)
                results.append(extract_metrics(full_path))

    print(json.dumps(results, indent=None))


if __name__ == "__main__":
    main()