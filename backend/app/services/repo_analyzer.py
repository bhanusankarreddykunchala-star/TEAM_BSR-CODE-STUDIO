"""Static code, AST, dependency, and structure analyzer for imported repositories."""

import ast
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

from app.services.security import IGNORED_DIRS


EXTENSION_LANGUAGES: Dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".json": "JSON",
    ".md": "Markdown",
    ".yml": "YAML",
    ".yaml": "YAML",
    ".toml": "TOML",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".sh": "Shell",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
}

TEXT_EXTENSIONS = set(EXTENSION_LANGUAGES.keys()) | {".txt", ".env", ".ini", ".cfg", ".gitignore"}


def _is_test_file(rel_path: str) -> bool:
    lower = rel_path.lower()
    name = Path(lower).name
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
        or "/tests/" in f"/{lower}"
        or lower.startswith("tests/")
    )


def _estimate_python_complexity(node: ast.AST) -> int:
    """Estimate cyclomatic complexity of a Python AST node."""
    complexity = 1
    for child in ast.walk(node):
        if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor, ast.ExceptHandler, ast.With, ast.AsyncWith)):
            complexity += 1
        elif isinstance(child, ast.BoolOp):
            complexity += max(1, len(child.values) - 1)
    return complexity


def _analyze_python_source(source: str) -> Tuple[Dict[str, Any], List[str], float, List[Dict[str, Any]]]:
    """Extract classes, functions, imports, complexity, and code opportunities via Python AST."""
    symbols: Dict[str, Any] = {"classes": [], "functions": []}
    imports: List[str] = []
    opportunities: List[Dict[str, Any]] = []

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return (
            {"classes": [], "functions": [], "syntax_error": str(exc)},
            [],
            1.0,
            [{"type": "syntax_error", "detail": f"Syntax error at line {exc.lineno}: {exc.msg}", "severity": "high"}],
        )

    complexities: List[int] = []
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            imports.append(mod)
        elif isinstance(node, ast.ClassDef):
            methods = [
                {
                    "name": item.name,
                    "lineno": item.lineno,
                    "args": [a.arg for a in item.args.args],
                    "has_docstring": bool(ast.get_docstring(item)),
                    "complexity": _estimate_python_complexity(item),
                }
                for item in node.body
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            symbols["classes"].append(
                {
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": getattr(node, "end_lineno", node.lineno),
                    "has_docstring": bool(ast.get_docstring(node)),
                    "methods": methods,
                }
            )
            for m in methods:
                complexities.append(m["complexity"])
                if not m["has_docstring"] and not m["name"].startswith("_"):
                    opportunities.append(
                        {
                            "type": "missing_docstring",
                            "symbol": f"{node.name}.{m['name']}",
                            "line": m["lineno"],
                            "severity": "low",
                            "detail": f"Public method {node.name}.{m['name']} lacks a docstring.",
                        }
                    )
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            comp = _estimate_python_complexity(node)
            complexities.append(comp)
            has_doc = bool(ast.get_docstring(node))
            symbols["functions"].append(
                {
                    "name": node.name,
                    "lineno": node.lineno,
                    "end_lineno": getattr(node, "end_lineno", node.lineno),
                    "args": [a.arg for a in node.args.args],
                    "has_docstring": has_doc,
                    "complexity": comp,
                    "is_async": isinstance(node, ast.AsyncFunctionDef),
                }
            )
            if comp >= 5:
                opportunities.append(
                    {
                        "type": "high_complexity",
                        "symbol": node.name,
                        "line": node.lineno,
                        "severity": "medium",
                        "detail": f"Function '{node.name}' has cyclomatic complexity {comp}; good candidate for edge-case testing.",
                    }
                )
            if not has_doc and not node.name.startswith("_"):
                opportunities.append(
                    {
                        "type": "missing_docstring",
                        "symbol": node.name,
                        "line": node.lineno,
                        "severity": "low",
                        "detail": f"Public function '{node.name}' lacks specification docstring.",
                    }
                )

    # Detect TODO/FIXME/Known edge-case comments
    for idx, line in enumerate(source.splitlines(), start=1):
        upper = line.upper()
        if "TODO" in upper or "FIXME" in upper or "KNOWN EDGE" in upper or "BUG" in upper:
            opportunities.append(
                {
                    "type": "annotated_issue",
                    "symbol": f"line:{idx}",
                    "line": idx,
                    "severity": "high",
                    "detail": line.strip()[:160],
                }
            )

    avg_comp = round(sum(complexities) / len(complexities), 2) if complexities else 1.0
    return symbols, sorted(set(imports)), avg_comp, opportunities


def _analyze_js_ts_source(source: str) -> Tuple[Dict[str, Any], List[str], float]:
    """Lightweight regex-based symbol and import extractor for JS/TS files."""
    fn_matches = re.findall(r"(?:export\s+)?(?:async\s+)?function\s+([A-Za-z0-9_]+)\s*\(", source)
    cls_matches = re.findall(r"(?:export\s+)?class\s+([A-Za-z0-9_]+)", source)
    imp_matches = re.findall(r"""import\s+.*?\s+from\s+['"]([^'"]+)['"]""", source)
    symbols = {
        "classes": [{"name": c, "methods": []} for c in cls_matches],
        "functions": [{"name": f, "complexity": 1} for f in fn_matches],
    }
    return symbols, sorted(set(imp_matches)), 1.5 if fn_matches else 1.0


def _parse_dependencies(repo_dir: Path) -> List[Dict[str, str]]:
    """Inspect dependency manifests in the repository root."""
    deps: List[Dict[str, str]] = []
    req_file = repo_dir / "requirements.txt"
    if req_file.exists():
        for raw in req_file.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if line and not line.startswith("#"):
                pkg = re.split(r"[=<>!~]", line)[0].strip()
                deps.append({"name": pkg, "spec": line, "ecosystem": "python"})

    pkg_json = repo_dir / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="ignore"))
            for section in ("dependencies", "devDependencies"):
                for name, ver in (data.get(section) or {}).items():
                    deps.append({"name": name, "spec": f"{name}@{ver}", "ecosystem": "npm"})
        except json.JSONDecodeError:
            pass

    pyproject = repo_dir / "pyproject.toml"
    if pyproject.exists():
        content = pyproject.read_text(encoding="utf-8", errors="ignore")
        for match in re.findall(r'"([A-Za-z0-9_\-]+[^"]*)"', content):
            if len(match) < 60:
                pkg = re.split(r"[=<>!~ \[]", match)[0].strip()
                if pkg:
                    deps.append({"name": pkg, "spec": match, "ecosystem": "python"})
    return deps[:80]


def _detect_frameworks(deps: List[Dict[str, str]], languages: Dict[str, int]) -> List[str]:
    names = {d["name"].lower() for d in deps}
    frameworks: List[str] = []
    checks = [
        ("fastapi", "FastAPI"),
        ("django", "Django"),
        ("flask", "Flask"),
        ("pytest", "Pytest"),
        ("sqlalchemy", "SQLAlchemy"),
        ("pydantic", "Pydantic"),
        ("react", "React"),
        ("next", "Next.js"),
        ("vite", "Vite"),
        ("tailwindcss", "Tailwind CSS"),
        ("express", "Express"),
    ]
    for key, label in checks:
        if key in names:
            frameworks.append(label)
    if not frameworks and "Python" in languages:
        frameworks.append("Python Standard Library")
    return frameworks


def _build_folder_tree(rel_paths: List[str]) -> Dict[str, Any]:
    root: Dict[str, Any] = {"name": "/", "type": "dir", "children": {}}
    for rel in sorted(rel_paths):
        parts = rel.split("/")
        cur = root
        for i, part in enumerate(parts):
            is_last = i == len(parts) - 1
            if is_last:
                cur["children"][part] = {"name": part, "type": "file", "path": rel}
            else:
                if part not in cur["children"]:
                    cur["children"][part] = {"name": part, "type": "dir", "children": {}}
                cur = cur["children"][part]

    def _flatten(node: Dict[str, Any]) -> Dict[str, Any]:
        if node["type"] == "file":
            return node
        children = [_flatten(v) for v in node["children"].values()]
        children.sort(key=lambda c: (0 if c["type"] == "dir" else 1, c["name"].lower()))
        return {"name": node["name"], "type": "dir", "children": children}

    return _flatten(root)


def analyze_repository_on_disk(repo_dir: Path) -> Dict[str, Any]:
    """Walk an imported repository on disk and compute complete structural & AST intelligence."""
    files_data: List[Dict[str, Any]] = []
    lang_counter: Counter[str] = Counter()
    all_opportunities: List[Dict[str, Any]] = []
    total_lines = 0
    total_functions = 0
    total_classes = 0
    test_file_count = 0
    source_file_count = 0

    for path in sorted(repo_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_dir).as_posix()
        parts = rel.split("/")
        if any(p in IGNORED_DIRS for p in parts):
            continue

        ext = path.suffix.lower()
        language = EXTENSION_LANGUAGES.get(ext, "Other")
        size_bytes = path.stat().st_size
        is_test = _is_test_file(rel)

        if ext in TEXT_EXTENSIONS or size_bytes < 200_000:
            content = path.read_text(encoding="utf-8", errors="ignore")
            line_count = len(content.splitlines())
        else:
            content = ""
            line_count = 0

        total_lines += line_count
        if language != "Other":
            lang_counter[language] += line_count or 1

        symbols: Dict[str, Any] = {"classes": [], "functions": []}
        imports: List[str] = []
        complexity = 1.0

        if ext == ".py" and content:
            symbols, imports, complexity, file_opps = _analyze_python_source(content)
            for opp in file_opps:
                opp["file"] = rel
                all_opportunities.append(opp)
        elif ext in {".ts", ".tsx", ".js", ".jsx"} and content:
            symbols, imports, complexity = _analyze_js_ts_source(content)

        total_functions += len(symbols.get("functions", []))
        total_classes += len(symbols.get("classes", []))
        if is_test:
            test_file_count += 1
        elif ext in {".py", ".ts", ".tsx", ".js", ".jsx"}:
            source_file_count += 1

        files_data.append(
            {
                "relative_path": rel,
                "language": language,
                "extension": ext,
                "size_bytes": size_bytes,
                "line_count": line_count,
                "is_test": is_test,
                "symbols_json": symbols,
                "imports_json": imports,
                "complexity_score": complexity,
            }
        )

    # Identify modules without corresponding tests
    test_names_blob = " ".join(f["relative_path"].lower() for f in files_data if f["is_test"])
    for f in files_data:
        if not f["is_test"] and f["extension"] == ".py" and Path(f["relative_path"]).stem != "__init__":
            stem = Path(f["relative_path"]).stem.lower()
            if stem not in test_names_blob:
                all_opportunities.append(
                    {
                        "type": "missing_test_coverage",
                        "file": f["relative_path"],
                        "symbol": stem,
                        "line": 1,
                        "severity": "medium",
                        "detail": f"Module '{f['relative_path']}' has no dedicated unit test file matching '{stem}'.",
                    }
                )

    deps = _parse_dependencies(repo_dir)
    languages = dict(lang_counter.most_common())
    primary_language = next(iter(languages.keys()), "Unknown")
    frameworks = _detect_frameworks(deps, languages)
    folder_structure = _build_folder_tree([f["relative_path"] for f in files_data])

    return {
        "primary_language": primary_language,
        "total_files": len(files_data),
        "total_lines": total_lines,
        "languages": languages,
        "frameworks": frameworks,
        "dependencies": deps,
        "folder_structure": folder_structure,
        "files": files_data,
        "opportunities": all_opportunities[:50],
        "symbols_summary": {
            "total_classes": total_classes,
            "total_functions": total_functions,
            "source_files": source_file_count,
            "test_files": test_file_count,
            "test_to_source_ratio": round(test_file_count / max(source_file_count, 1), 2),
        },
    }
