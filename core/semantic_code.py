#!/usr/bin/env python3
"""
HYDRA V3.2 Semantic Code Intelligence Engine (Phase 8 — Serena-Inspired)
========================================================================
100% original HYDRA implementation using Python's `ast` module (MIT-clean;
contains ZERO GPL-3.0 code from `oraios/serena`).

Answers structural codebase questions:
  - Where is this symbol defined? (`find_definition`)
  - Which modules call or import it? (`find_references`)
  - What depends on this class? (`class_dependents`)
  - What could break if this symbol changes? (`impact_analysis`)
  - Are there duplicate implementations? (`find_duplicate_functions`)
  - What tests cover this behavior? (`find_covering_tests`)
"""

import ast
import os
import pathlib
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

SKIP_DIRS = {".venv", "__pycache__", ".git", "node_modules", "unsloth", "backups"}


@dataclass
class SymbolDef:
    name: str
    kind: str  # function | async_function | class | method
    file: str
    line: int
    args: List[str] = field(default_factory=list)
    bases: List[str] = field(default_factory=list)
    docstring: str = ""


class SemanticCodeEngine:
    """AST-based structural codebase index & dependency analyzer."""

    def __init__(self, workspace_root: Optional[pathlib.Path] = None):
        self.workspace_root = pathlib.Path(workspace_root or pathlib.Path(__file__).resolve().parent.parent)
        self.definitions: Dict[str, List[SymbolDef]] = defaultdict(list)
        self.references: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.imports_by_file: Dict[str, List[str]] = defaultdict(list)
        self._indexed = False

    def index_workspace(self, force: bool = False) -> Dict[str, int]:
        if self._indexed and not force:
            return {"files": len(self.imports_by_file), "symbols": sum(len(v) for v in self.definitions.values())}

        self.definitions.clear()
        self.references.clear()
        self.imports_by_file.clear()
        file_count = 0

        for dirpath, dirnames, filenames in os.walk(self.workspace_root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for fname in filenames:
                if not fname.endswith(".py"):
                    continue
                fp = pathlib.Path(dirpath) / fname
                rel = str(fp.relative_to(self.workspace_root)).replace("\\", "/")
                try:
                    src = fp.read_text(encoding="utf-8", errors="replace")
                    tree = ast.parse(src)
                except SyntaxError:
                    continue
                file_count += 1
                self._visit_module(tree, rel)

        self._indexed = True
        return {"files": file_count, "symbols": sum(len(v) for v in self.definitions.values())}

    def _visit_module(self, tree: ast.AST, rel_path: str):
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                kind = "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function"
                doc = (ast.get_docstring(node) or "").splitlines()[0][:120] if ast.get_docstring(node) else ""
                args = [a.arg for a in node.args.args]
                self.definitions[node.name].append(SymbolDef(node.name, kind, rel_path, node.lineno, args=args, docstring=doc))
            elif isinstance(node, ast.ClassDef):
                doc = (ast.get_docstring(node) or "").splitlines()[0][:120] if ast.get_docstring(node) else ""
                bases = [ast.unparse(b) if hasattr(ast, "unparse") else "" for b in node.bases]
                self.definitions[node.name].append(SymbolDef(node.name, "class", rel_path, node.lineno, bases=bases, docstring=doc))
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    self.imports_by_file[rel_path].append(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.imports_by_file[rel_path].append(node.module)
                for alias in node.names:
                    self.references[alias.name].append({"file": rel_path, "line": node.lineno, "kind": "import"})
            elif isinstance(node, ast.Call):
                fn_name = None
                if isinstance(node.func, ast.Name):
                    fn_name = node.func.id
                elif isinstance(node.func, ast.Attribute):
                    fn_name = node.func.attr
                if fn_name:
                    self.references[fn_name].append({"file": rel_path, "line": node.lineno, "kind": "call"})

    def find_definition(self, symbol: str) -> List[Dict[str, Any]]:
        self.index_workspace()
        return [d.__dict__ for d in self.definitions.get(symbol, [])]

    def find_references(self, symbol: str) -> List[Dict[str, Any]]:
        self.index_workspace()
        return list(self.references.get(symbol, []))

    def class_dependents(self, class_name: str) -> Dict[str, Any]:
        self.index_workspace()
        subclasses = []
        for defs in self.definitions.values():
            for d in defs:
                if d.kind == "class" and any(class_name in b for b in d.bases):
                    subclasses.append({"class": d.name, "file": d.file, "line": d.line})
        refs = self.find_references(class_name)
        return {"class": class_name, "subclasses": subclasses, "references": refs[:30]}

    def impact_analysis(self, symbol: str) -> Dict[str, Any]:
        defs = self.find_definition(symbol)
        refs = self.find_references(symbol)
        impacted_files = sorted({r["file"] for r in refs})
        test_files = [f for f in impacted_files if f.startswith("tests/") or "test_" in f]
        return {
            "symbol": symbol,
            "defined_in": defs,
            "impacted_file_count": len(impacted_files),
            "impacted_files": impacted_files[:30],
            "covering_tests": test_files,
        }

    def find_duplicate_functions(self, min_occurrences: int = 3) -> Dict[str, List[str]]:
        self.index_workspace()
        dups: Dict[str, List[str]] = {}
        for name, defs in self.definitions.items():
            if name.startswith("_") or name in ("main", "test", "run", "to_dict"):
                continue
            files = sorted({d.file for d in defs})
            if len(files) >= min_occurrences:
                dups[name] = files
        return dups


semantic_code_engine = SemanticCodeEngine()
