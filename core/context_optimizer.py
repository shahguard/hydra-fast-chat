"""
HYDRA Context Optimizer — AST-driven Code Skeleton Map
=======================================================
Uses Python's native `ast` module to scan source directories and produce
highly-compressed "Code Skeleton Maps" — extracting only class signatures,
function/method definitions (with docstring summaries), and top-level comments.

Purpose:
  Replace full-file reads with a skeletal overview so LLM context is spent on
  high-value reasoning, not on raw source text. The LLM can then request full
  file reads only for the specific paths it intends to modify.

Usage:
  from core.context_optimizer import build_skeleton_map, format_skeleton_map

  skeleton = build_skeleton_map("core")        # Scan the core/ directory
  context_chunk = format_skeleton_map(skeleton) # ~500 tokens vs 5000+ tokens
"""

import ast
import pathlib
import sys
from typing import List, Dict, Optional

class RepomixPacker:
    """Repomix-style compression encoder with Multi-Repository Diff Assembly support."""
    def __init__(self, target_dirs: List[str] = None):
        if isinstance(target_dirs, str):
            self.target_dirs = [pathlib.Path(target_dirs)]
        elif target_dirs:
            self.target_dirs = [pathlib.Path(d) for d in target_dirs]
        else:
            self.target_dirs = [pathlib.Path(".")]

    def pack(self) -> str:
        """Bundle directory contents into structured XML grouped sequentially by repository target."""
        xml_parts = []
        for target_dir in self.target_dirs:
            repo_name = target_dir.name or "root"
            xml_parts.append(f'<repository name="{repo_name}">')
            for fp in target_dir.rglob("*"):
                if fp.is_file():
                    if ".git" in fp.parts or "__pycache__" in fp.parts or fp.name.endswith(".pyc"):
                        continue
                    try:
                        content = fp.read_text(encoding="utf-8")
                        xml_parts.append(f'  <file path="{fp.relative_to(target_dir)}">\n{content}\n  </file>')
                    except Exception:
                        continue
            xml_parts.append('</repository>')
        return "\n".join(xml_parts)


# ──────────────────────────────────────────────────────────────────────
# AST NODE VISITORS
# ──────────────────────────────────────────────────────────────────────


class _SkeletonVisitor(ast.NodeVisitor):
    """
    Walks a single Python module's AST and collects skeleton entries:
      - Class definitions (name, bases, docstring summary, methods)
      - Function definitions (name, args, docstring summary)
      - Module-level comments (extracted from body interleaving)
    """

    def __init__(self, source_lines: List[str]):
        self.source_lines = source_lines
        self.entries: List[Dict] = []
        self._current_class: Optional[str] = None

    def _get_docstring_summary(self, node: ast.AST) -> str:
        """Extract the first line of a docstring from a node."""
        body = getattr(node, "body", [])
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            doc = body[0].value.value
            if isinstance(doc, str):
                # Return first line only
                first_line = doc.strip().split("\n")[0][:120]
                return first_line
        return ""

    def _get_line_comment(self, lineno: int) -> str:
        """Get trailing comment on a specific source line, if any."""
        idx = lineno - 1
        if 0 <= idx < len(self.source_lines):
            line = self.source_lines[idx]
            # Find # outside of strings — simple heuristic
            if "#" in line:
                comment_start = line.index("#")
                # Check if # is inside a string literal (simplified)
                before = line[:comment_start]
                if before.count('"') % 2 == 0 and before.count("'") % 2 == 0:
                    return line[comment_start + 1 :].strip()
        return ""

    def _format_args(self, node: ast.FunctionDef) -> str:
        """Format function arguments into a compact signature string."""
        args = node.args
        parts = []
        # Positional args
        for arg in args.args:
            parts.append(arg.arg)
        # *args
        if args.vararg:
            parts.append(f"*{args.vararg.arg}")
        # Keyword-only args
        for arg in args.kwonlyargs:
            parts.append(f"{arg.arg}=")
        # **kwargs
        if args.kwarg:
            parts.append(f"**{args.kwarg.arg}")
        return ", ".join(parts)

    def visit_ClassDef(self, node: ast.ClassDef):
        """Record class definitions, bases, and nested methods."""
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(f"{self._get_attr_name(base)}")

        doc_summary = self._get_docstring_summary(node)
        comment = self._get_line_comment(node.lineno)

        class_entry: Dict = {
            "type": "class",
            "name": node.name,
            "bases": bases,
            "doc": doc_summary,
            "comment": comment,
            "lineno": node.lineno,
            "methods": [],
        }

        # Recurse into methods
        old_class = self._current_class
        self._current_class = node.name
        for child in node.body:
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                method_entry = self._make_function_entry(child, is_method=True)
                class_entry["methods"].append(method_entry)
        self._current_class = old_class

        self.entries.append(class_entry)
        # Do NOT recurse deeper into class body (methods already handled)

    def _get_attr_name(self, node: ast.Attribute) -> str:
        """Reconstruct a dotted attribute name from AST."""
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))

    def _make_function_entry(self, node: ast.AST, is_method: bool = False) -> Dict:
        """Create a skeleton entry for a function definition."""
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return {}
        is_async = isinstance(node, ast.AsyncFunctionDef)
        doc_summary = self._get_docstring_summary(node)
        comment = self._get_line_comment(node.lineno)
        args_str = self._format_args(node)

        return {
            "type": "method" if is_method else "function",
            "name": node.name,
            "args": args_str,
            "doc": doc_summary,
            "comment": comment,
            "is_async": is_async,
            "lineno": node.lineno,
            "decorators": [self._get_decorator_name(d) for d in node.decorator_list],
        }

    def _get_decorator_name(self, node: ast.AST) -> str:
        """Extract a decorator name from AST."""
        if isinstance(node, ast.Name):
            return node.id
        elif isinstance(node, ast.Attribute):
            return self._get_attr_name(node)
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                return f"{node.func.id}(...)"
            elif isinstance(node.func, ast.Attribute):
                return f"{self._get_attr_name(node.func)}(...)"
        return "..."

    def visit_FunctionDef(self, node: ast.FunctionDef):
        """Top-level functions only (methods handled via visit_ClassDef)."""
        if self._current_class is None:
            entry = self._make_function_entry(node, is_method=False)
            self.entries.append(entry)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef):
        """Top-level async functions."""
        if self._current_class is None:
            entry = self._make_function_entry(node, is_method=False)
            self.entries.append(entry)


# ──────────────────────────────────────────────────────────────────────
# MODULE-LEVEL COMMENT EXTRACTION
# ──────────────────────────────────────────────────────────────────────


def _extract_module_comments(source: str) -> List[str]:
    """
    Extract top-level comments (lines starting with #) from source.
    Skips shebang lines, encoding declarations, and inline comments.
    """
    comments = []
    for line in source.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            # Skip shebang and encoding
            if stripped.startswith("#!") or "coding" in stripped:
                continue
            comments.append(stripped[1:].strip())
    return comments


# ──────────────────────────────────────────────────────────────────────
# PER-FILE SKELETON BUILDER
# ──────────────────────────────────────────────────────────────────────


def _scan_file(filepath: pathlib.Path) -> Optional[Dict]:
    """
    Scan a single Python file and return its skeleton data.
    Returns None if the file cannot be parsed.
    """
    try:
        source = filepath.read_text(encoding="utf-8", errors="replace")
    except (IOError, PermissionError) as e:
        return {"file": str(filepath), "error": str(e), "entries": [], "comments": []}

    try:
        tree = ast.parse(source, filename=str(filepath))
    except SyntaxError as e:
        return {"file": str(filepath), "error": f"SyntaxError: {e}", "entries": [], "comments": []}

    source_lines = source.splitlines()
    visitor = _SkeletonVisitor(source_lines)
    visitor.visit(tree)

    module_comments = _extract_module_comments(source)

    return {
        "file": str(filepath),
        "entries": visitor.entries,
        "comments": module_comments,
    }


# ──────────────────────────────────────────────────────────────────────
# MULTI-LANGUAGE SKELETON SCANNER (Rust, JS, TS)
# ──────────────────────────────────────────────────────────────────────

import re as _re

# Regex patterns for lightweight "AST-like" structural scanning
# of non-Python languages (Rust, JavaScript, TypeScript).

_LANG_PATTERNS: dict = {
    ".rs": {
        "comment": _re.compile(r"//(.+)$|/\*(.*?)\*/"),
        "struct": _re.compile(r"^\s*struct\s+(\w+)(?:<([^>]+)>)?"),
        "enum": _re.compile(r"^\s*enum\s+(\w+)"),
        "fn": _re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*\(([^)]*)\)"),
        "impl": _re.compile(r"^\s*impl(?:<[^>]+>)?\s+(\w+)"),
        "trait": _re.compile(r"^\s*(?:pub\s+)?trait\s+(\w+)"),
        "type": _re.compile(r"^\s*(?:pub\s+)?type\s+(\w+)"),
    },
    ".js": {
        "comment": _re.compile(r"//(.+)$|/\*(.*?)\*/"),
        "function": _re.compile(r"^\s*(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)"),
        "class": _re.compile(r"^\s*class\s+(\w+)(?:\s+extends\s+(\w+))?"),
        "arrow": _re.compile(r"^\s*(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(?[^)]*\)?\s*=>"),
        "method": _re.compile(r"^\s*(?:async\s+)?(\w+)\s*\(([^)]*)\)\s*\{"),
        "export": _re.compile(r"^\s*export\s+(default\s+)?(?:function|class|const|let|var)\s+(\w+)"),
    },
    ".ts": {
        "comment": _re.compile(r"//(.+)$|/\*(.*?)\*/"),
        "function": _re.compile(r"^\s*(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)"),
        "class": _re.compile(r"^\s*(?:export\s+)?(?:abstract\s+)?class\s+(\w+)(?:\s+extends\s+(\w+))?(?:\s+implements\s+([^{]+))?"),
        "interface": _re.compile(r"^\s*(?:export\s+)?interface\s+(\w+)(?:\s+extends\s+([^{]+))?"),
        "type": _re.compile(r"^\s*(?:export\s+)?type\s+(\w+)\s*="),
        "enum": _re.compile(r"^\s*(?:export\s+)?enum\s+(\w+)"),
        "arrow": _re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+(\w+)\s*:\s*(?:[^=]+)=\s*(?:async\s*)?\(?[^)]*\)?\s*=>"),
        "method": _re.compile(r"^\s*(?:async\s+)?(\w+)\s*\(([^)]*)\)\s*:\s*(?:[^=]+)?\s*\{"),
    },
}

# JSX/TSX use the same patterns as JS/TS
_LANG_PATTERNS[".jsx"] = _LANG_PATTERNS[".js"]
_LANG_PATTERNS[".tsx"] = _LANG_PATTERNS[".ts"]


def _scan_file_multilang(filepath: pathlib.Path) -> Optional[Dict]:
    """
    Scan a non-Python source file (.rs, .js, .ts, .jsx, .tsx)
    using regex-based structural extraction.

    Returns same dict format as _scan_file() for compatibility.
    """
    ext = filepath.suffix.lower()
    patterns = _LANG_PATTERNS.get(ext)
    if not patterns:
        return None

    try:
        source = filepath.read_text(encoding="utf-8", errors="replace")
    except (IOError, PermissionError) as e:
        return {"file": str(filepath), "error": str(e), "entries": [], "comments": []}

    source_lines = source.splitlines()
    entries = []
    in_block_comment = False

    for lineno, line in enumerate(source_lines, 1):
        stripped = line.strip()

        # Skip block comments
        if in_block_comment:
            if "*/" in stripped:
                in_block_comment = False
            continue
        if stripped.startswith("/*"):
            if "*/" not in stripped:
                in_block_comment = True
                continue
            # Single-line block comment — skip
            continue

        # Skip import/use lines
        if stripped.startswith(("import ", "use ", "from ", "#!", "//")):
            continue

        lang = ext  # .rs, .js, .ts, etc.
        matched = False

        # Try each pattern
        for entry_type, pattern in patterns.items():
            if entry_type == "comment":
                continue  # comments handled via block skip above
            m = pattern.search(stripped)
            if m:
                name = m.group(1) if m.lastindex >= 1 else ""
                args = m.group(2) if m.lastindex >= 2 else ""
                extra = m.group(3) if m.lastindex >= 3 else ""
                entries.append({
                    "type": entry_type,
                    "name": name,
                    "args": args.strip() if args else "",
                    "extra": extra.strip() if extra else "",
                    "lineno": lineno,
                })
                matched = True
                break

        # Capture trailing // comments on structural lines
        if matched and "//" in stripped:
            # comment already handled implicitly
            pass

    return {
        "file": str(filepath),
        "entries": entries,
        "comments": [],
    }

# ──────────────────────────────────────────────────────────────────────
# DIRECTORY SKELETON MAP BUILDER
# ──────────────────────────────────────────────────────────────────────


def build_skeleton_map(
    target_dir: str,
    exclude_dirs: Optional[List[str]] = None,
    max_files: int = 50,
) -> Dict[str, Dict]:
    """
    Scan a directory tree and build a Code Skeleton Map.

    Args:
        target_dir: Root directory path to scan.
        exclude_dirs: List of directory names to skip (e.g. __pycache__, .git).
        max_files: Maximum number of files to process (safety limit).

    Returns:
        Dict mapping relative file paths to their skeleton data.
    """
    if exclude_dirs is None:
        exclude_dirs = ["__pycache__", ".git", ".venv", "venv", "node_modules", ".mypy_cache", ".pytest_cache"]

    root = pathlib.Path(target_dir)
    if not root.exists():
        return {"_error": f"Directory not found: {target_dir}"}

    skeleton_map: Dict[str, Dict] = {}
    processed = 0

    # Supported source file extensions
    _extensions = (".py", ".rs", ".js", ".jsx", ".ts", ".tsx")

    # Walk the directory tree for all supported source files
    for src_file in sorted(root.rglob("*")):
        if processed >= max_files:
            break

        # Skip non-source files
        if src_file.suffix.lower() not in _extensions:
            continue

        # Check exclusion
        should_skip = False
        for part in src_file.relative_to(root).parts:
            if part in exclude_dirs:
                should_skip = True
                break
        if should_skip:
            continue

        # Generate relative path
        try:
            rel_path = str(src_file.relative_to(root))
        except ValueError:
            rel_path = str(src_file)

        # Use Python AST for .py, regex scanner for Rust/JS/TS
        if src_file.suffix.lower() == ".py":
            skeleton = _scan_file(src_file)
        else:
            skeleton = _scan_file_multilang(src_file)
        if skeleton and skeleton.get("entries") or skeleton.get("comments"):
            skeleton_map[rel_path] = skeleton
            processed += 1

    # Include metadata
    skeleton_map["_meta"] = {
        "target_dir": target_dir,
        "files_scanned": processed,
        "total_size_bytes": sum(
            len(str(v.get("entries", [])) + str(v.get("comments", [])))
            for k, v in skeleton_map.items()
            if not k.startswith("_")
        ),
    }

    return skeleton_map


# ──────────────────────────────────────────────────────────────────────
# FORMATTER — Compress skeleton into token-efficient text
# ──────────────────────────────────────────────────────────────────────


def format_skeleton_map(skeleton_map: Dict[str, Dict], max_chars: int = 8000) -> str:
    """
    Format a Code Skeleton Map into a compact text representation
    suitable for inclusion in LLM prompts.

    Args:
        skeleton_map: Output from build_skeleton_map().
        max_chars: Maximum character length (safety limit).

    Returns:
        Compact string representation of the codebase skeleton.
    """
    parts = ["<code_skeleton_map>", ""]

    for filepath in sorted(skeleton_map.keys()):
        if filepath.startswith("_"):
            continue  # Skip metadata

        data = skeleton_map[filepath]
        if data.get("error"):
            parts.append(f"  <!-- {filepath}: ERROR - {data['error']} -->")
            continue

        entries = data.get("entries", [])
        comments = data.get("comments", [])

        if not entries and not comments:
            continue

        # File header
        parts.append(f"  [FILE] {filepath}")
        if comments:
            for c in comments:
                parts.append(f"    # {c}")

        if entries:
            for entry in entries:
                entry_type = entry.get("type", "?")
                name = entry.get("name", "?")
                doc = entry.get("doc", "")
                bases = entry.get("bases", [])
                comment = entry.get("comment", "")

                if entry_type == "class":
                    bases_str = f"({', '.join(bases)})" if bases else ""
                    doc_str = f"  # {doc}" if doc else ""
                    cmt_str = f"  // {comment}" if comment and not doc else ""
                    parts.append(f"    [CLASS] {name}{bases_str}{doc_str}{cmt_str}")

                    # Methods
                    for method in entry.get("methods", []):
                        m_name = method.get("name", "?")
                        m_args = method.get("args", "")
                        m_doc = method.get("doc", "")
                        m_cmt = method.get("comment", "")
                        m_async = method.get("is_async", False)
                        m_decos = method.get("decorators", [])
                        prefix = "async " if m_async else ""
                        deco_str = f" @{', '.join(m_decos)}" if m_decos else ""
                        m_doc_str = f"  # {m_doc}" if m_doc else ""
                        m_cmt_str = f"  // {m_cmt}" if m_cmt and not m_doc else ""
                        parts.append(f"      {prefix}{m_name}({m_args}){deco_str}{m_doc_str}{m_cmt_str}")

                elif entry_type in ("function", "method"):
                    args = entry.get("args", "")
                    is_async = entry.get("is_async", False)
                    decos = entry.get("decorators", [])
                    prefix = "async " if is_async else ""
                    deco_str = f" @{', '.join(decos)}" if decos else ""
                    doc_str = f"  # {doc}" if doc else ""
                    cmt_str = f"  // {comment}" if comment and not doc else ""
                    parts.append(f"    [FN] {prefix}{name}({args}){deco_str}{doc_str}{cmt_str}")

        parts.append("")  # Blank line between files

    parts.append("</code_skeleton_map>")

    result = "\n".join(parts)

    # Truncate if over max_chars
    if len(result) > max_chars:
        result = result[:max_chars] + "\n  ... (truncated)"

    return result


# ──────────────────────────────────────────────────────────────────────
# TOKEN ESTIMATION UTILITY
# ──────────────────────────────────────────────────────────────────────


def estimate_tokens(text: str) -> int:
    """
    Rough token count estimate (chars / 3.5, a common heuristic for
    code-heavy text). Accurate enough for context budget planning.
    """
    return max(1, int(len(text) / 3.5))


def compression_ratio(original_chars: int, skeleton_chars: int) -> float:
    """
    Calculate compression ratio. >1 means the skeleton is smaller.
    """
    if skeleton_chars == 0:
        return 0.0
    return round(original_chars / skeleton_chars, 2)


# ──────────────────────────────────────────────────────────────────────
# DIRECT INTEGRATION HOOK
# ──────────────────────────────────────────────────────────────────────


def get_codebase_context(
    target_dir: str = ".",
    max_chars: int = 6000,
) -> str:
    """
    One-call function: build skeleton map and format it.
    Designed to be called from data_distiller.py prompt constructors.

    Args:
        target_dir: Directory to scan (e.g. "." for project root).
        max_chars: Maximum character length for the output context.

    Returns:
        Compact XML-tagged string ready for LLM prompt injection.
    """
    try:
        skeleton = build_skeleton_map(target_dir)
        context = format_skeleton_map(skeleton, max_chars=max_chars)
        return context
    except Exception as e:
        # Graceful degradation: return minimal error context
        return (
            "<code_skeleton_map>\n"
            f"  <!-- Context optimizer unavailable: {e} -->\n"
            "</code_skeleton_map>"
        )


# ──────────────────────────────────────────────────────────────────────
# STANDALONE TEST
# ──────────────────────────────────────────────────────────────────────

def _demo_scan():
    """Run a demo scan on the core/ directory and print stats."""
    print("=" * 60)
    print("  HYDRA Context Optimizer — AST Skeleton Map Demo")
    print("=" * 60)

    # Scan core/ directory
    print("\n  Scanning core/ directory...")
    skeleton = build_skeleton_map("core", max_files=30)

    # Format
    context = format_skeleton_map(skeleton)
    token_estimate = estimate_tokens(context)

    print(f"\n  Files scanned: {skeleton.get('_meta', {}).get('files_scanned', 0)}")
    print(f"  Skeleton length: {len(context)} chars (~{token_estimate} tokens)")
    print(f"\n  Generated Skeleton Map:\n")
    print(context)

    # Calculate real file sizes for comparison
    total_raw = 0
    for pyfile in pathlib.Path("core").rglob("*.py"):
        if "__pycache__" not in str(pyfile):
            total_raw += pyfile.stat().st_size
    ratio = compression_ratio(total_raw, len(context))
    print(f"\n  Raw source size: {total_raw} bytes")
    print(f"  Compression ratio: {ratio}x")
    print(f"  Token savings: ~{estimate_tokens(str(total_raw)) - token_estimate} tokens\n")

    return context


if __name__ == "__main__":
    _demo_scan()