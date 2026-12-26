#!/usr/bin/env python3
"""
HYDRA Real-World Document Extractor (Phase H)
=============================================
Supports real extraction from:
  - Plain text / Markdown / CSV / JSON (`.txt`, `.md`, `.csv`, `.json`)
  - Office Word & Excel (`.docx`, `.xlsx`) via native Python zipfile + XML parsing
  - PDF (`.pdf`) via `pypdf` if installed, or safe ASCII/UTF-8 stream fallback
  - Structured dimensional schedule extraction (`width_mm`, `height_mm`, `quantity`, `glass`)
"""

import csv
import io
import json
import pathlib
import re
import zipfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

from core.mcp_runtime import McpSecurityPolicy


def extract_text_from_file(file_path: pathlib.Path, policy: Optional[McpSecurityPolicy] = None) -> Dict[str, Any]:
    """Read and extract plain text from a workspace-validated document."""
    p = pathlib.Path(file_path).resolve()
    if policy is not None:
        ok, reason = policy.is_path_permitted(str(p))
        if not ok:
            raise PermissionError(f"Security Sandbox Breach: {reason}")
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"Document not found: {p}")

    ext = p.suffix.lower()
    if ext in (".txt", ".md", ".log", ".yaml", ".yml", ".py", ".ts", ".js"):
        text = p.read_text(encoding="utf-8", errors="replace")
        return {"path": str(p), "format": ext, "text": text, "method": "utf8_read"}

    if ext == ".json":
        raw = p.read_text(encoding="utf-8", errors="replace")
        return {"path": str(p), "format": ext, "text": raw, "json": json.loads(raw), "method": "json_read"}

    if ext == ".csv":
        raw = p.read_text(encoding="utf-8", errors="replace")
        rows = list(csv.DictReader(io.StringIO(raw)))
        return {"path": str(p), "format": ext, "text": raw, "rows": rows, "method": "csv_reader"}

    if ext == ".docx":
        with zipfile.ZipFile(p, "r") as zf:
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        texts = [elem.text for elem in root.iter() if elem.tag.endswith("}t") and elem.text]
        return {"path": str(p), "format": ext, "text": " ".join(texts), "method": "docx_xml"}

    if ext == ".xlsx":
        with zipfile.ZipFile(p, "r") as zf:
            shared: List[str] = []
            if "xl/sharedStrings.xml" in zf.namelist():
                s_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                shared = [e.text or "" for e in s_root.iter() if e.tag.endswith("}t")]
            sheet_texts: List[str] = []
            for name in sorted(zf.namelist()):
                if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                    sh_root = ET.fromstring(zf.read(name))
                    for c_elem in sh_root.iter():
                        if c_elem.tag.endswith("}v") and c_elem.text:
                            sheet_texts.append(c_elem.text)
            combined = " | ".join(shared + sheet_texts)
        return {"path": str(p), "format": ext, "text": combined, "method": "xlsx_xml"}

    if ext == ".pdf":
        try:
            import pypdf  # type: ignore
            reader = pypdf.PdfReader(str(p))
            pages = [page.extract_text() or "" for page in reader.pages]
            return {"path": str(p), "format": ext, "text": "\n".join(pages), "pages": len(pages), "method": "pypdf"}
        except ImportError:
            raw_bytes = p.read_bytes()
            # Extract printable ASCII/UTF-8 text spans as best-effort fallback
            spans = re.findall(rb"[\x20-\x7E]{4,}", raw_bytes)
            decoded = "\n".join(s.decode("ascii", errors="ignore") for s in spans[:2000])
            return {
                "path": str(p),
                "format": ext,
                "text": decoded,
                "method": "pdf_raw_fallback (install pypdf for full layout extraction)",
            }

    raise ValueError(f"Unsupported document format: {ext}")


def parse_dimensional_items(text: str) -> List[Dict[str, Any]]:
    """Parse real dimensional lines (e.g., '4381 x 2946 mm | qty: 1 | 12mm Toughened Clear')."""
    items: List[Dict[str, Any]] = []
    # Pattern 1: W x H (mm) ... qty: N ... spec
    pattern = re.compile(
        r"(\d+(?:\.\d+)?)\s*(?:mm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?(?:\s*\|\s*qty[:\s]*(\d+))?(?:\s*\|\s*([^\r\n|]+))?",
        re.IGNORECASE,
    )
    for m in pattern.finditer(text):
        w = float(m.group(1))
        h = float(m.group(2))
        qty = int(m.group(3)) if m.group(3) else 1
        spec = (m.group(4) or "Standard Glass").strip()
        items.append({
            "width_mm": w,
            "height_mm": h,
            "quantity": qty,
            "glass": spec,
        })
    return items


def extract_schedule_from_files(
    file_paths: List[pathlib.Path],
    policy: Optional[McpSecurityPolicy] = None,
) -> Dict[str, Any]:
    """Extract dimensional schedule items from real workspace files."""
    all_items: List[Dict[str, Any]] = []
    sources: List[str] = []
    for fp in file_paths:
        res = extract_text_from_file(fp, policy=policy)
        sources.append(fp.name)
        if "json" in res and isinstance(res["json"], dict) and "items" in res["json"]:
            all_items.extend(res["json"]["items"])
        else:
            all_items.extend(parse_dimensional_items(res.get("text", "")))

    return {
        "source_files": sources,
        "items": all_items,
        "extracted_count": len(all_items),
        "verified": False,
    }
