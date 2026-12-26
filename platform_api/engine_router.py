"""HYDRA Thinking Engine v1.1 HTTP Adapter (`platform_api/engine_router.py`).

Exposes:
  - `ask_engine(question)` -> `Answer.to_dict()` (plus `teacher_notice` for CANDIDATE)
  - `set_teacher_pin(pin)` -> stores salted PBKDF2-SHA256 hash in `data/.teacher_pin.json` (never in repo/JS)
  - `record_engine_feedback(...)` -> `signal_source` is set strictly by the SERVER from auth/endpoint,
    never read from the client request body. Rate-limited on failed PIN attempts.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from hydra_engine.books import BookLearner, BookShelf
from hydra_engine.engine import HydraEngine
from hydra_engine.library import Library
from hydra_engine.llm import LocalLLM
from hydra_engine.memory import Memory

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
ENGINE_LIBRARY_DB = PROJECT_ROOT / "data" / "engine_library.db"
ENGINE_MEMORY_DB = PROJECT_ROOT / "data" / "engine_memory.db"
ENGINE_BOOKS_DB = PROJECT_ROOT / "data" / "engine_books.db"
TEACHER_CORRECTIONS_FILE = PROJECT_ROOT / "data" / "teacher_corrections.jsonl"
UPLOADS_DIR = PROJECT_ROOT / "uploads"
REPORTS_DIR = PROJECT_ROOT / "reports"
TEACHER_PIN_FILE = PROJECT_ROOT / "data" / ".teacher_pin.json"

MAX_BOOK_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MB
ALLOWED_BOOK_EXTENSIONS = {".md", ".txt"}
_LIVE_QUESTION_ACTIVE = threading.Event()

_PIN_FAIL_LOG: Dict[str, list[float]] = {}
PIN_MAX_FAILURES = 5
PIN_WINDOW_SEC = 60.0


class RateLimitError(PermissionError):
    """Raised when too many failed teacher PIN attempts occur within the window."""


def set_teacher_pin(pin: str, pin_file: Optional[pathlib.Path] = None) -> None:
    """Persist a salted PBKDF2-SHA256 hash of the teacher PIN in local config."""
    if not pin or len(str(pin)) < 4:
        raise ValueError("Teacher PIN must be at least 4 characters.")
    target = pathlib.Path(pin_file or TEACHER_PIN_FILE)
    target.parent.mkdir(parents=True, exist_ok=True)
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    target.write_text(json.dumps({"salt": salt, "hash": digest, "algo": "pbkdf2_sha256_120k"}, indent=2), encoding="utf-8")


def verify_teacher_pin(pin: str, *, client_key: str = "local", pin_file: Optional[pathlib.Path] = None) -> bool:
    """Verify salted+hashed teacher PIN with per-client rate limiting."""
    now = time.time()
    fails = [ts for ts in _PIN_FAIL_LOG.get(client_key, []) if now - ts < PIN_WINDOW_SEC]
    _PIN_FAIL_LOG[client_key] = fails
    if len(fails) >= PIN_MAX_FAILURES:
        raise RateLimitError(f"Too many failed teacher PIN attempts. Wait {int(PIN_WINDOW_SEC)}s.")

    target = pathlib.Path(pin_file or TEACHER_PIN_FILE)
    if not target.exists():
        fails.append(now)
        _PIN_FAIL_LOG[client_key] = fails
        raise PermissionError("Teacher PIN is not configured in local config.")

    data = json.loads(target.read_text(encoding="utf-8"))
    salt = str(data.get("salt", ""))
    expected = str(data.get("hash", ""))
    actual = hashlib.pbkdf2_hmac("sha256", str(pin).encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    if not hmac.compare_digest(actual, expected):
        fails.append(now)
        _PIN_FAIL_LOG[client_key] = fails
        raise PermissionError("Invalid Teacher PIN.")
    _PIN_FAIL_LOG[client_key] = []
    return True


def _ensure_library_indexed(lib: Library) -> int:
    """Copy-on-read index of existing workspace .md knowledge library into data/engine_library.db."""
    row = lib.db.execute("SELECT count(*) FROM chunks").fetchone()
    count = int(row[0]) if row else 0
    if count == 0:
        for md in sorted(PROJECT_ROOT.glob("*.md")):
            heading = md.stem
            buf = []
            for line in md.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("#"):
                    body = "\n".join(buf).strip()
                    if body:
                        for i in range(0, len(body), 1000):
                            piece = body[i : i + 1000].strip()
                            if piece:
                                lib.db.execute("INSERT INTO chunks VALUES(?,?,?)", (str(md), heading, piece))
                                count += 1
                    buf = []
                    heading = line.lstrip("# ").strip()
                else:
                    buf.append(line)
            body = "\n".join(buf).strip()
            if body:
                for i in range(0, len(body), 1000):
                    piece = body[i : i + 1000].strip()
                    if piece:
                        lib.db.execute("INSERT INTO chunks VALUES(?,?,?)", (str(md), heading, piece))
                        count += 1
        lib.db.commit()
    return count


def build_engine(llm_url: Optional[str] = None) -> tuple[HydraEngine, Library, Memory]:
    url = llm_url or os.environ.get("LLAMACPP_BASE_URL", "http://127.0.0.1:8080")
    ENGINE_LIBRARY_DB.parent.mkdir(parents=True, exist_ok=True)
    lib = Library(str(ENGINE_LIBRARY_DB))
    _ensure_library_indexed(lib)
    mem = Memory(str(ENGINE_MEMORY_DB))
    llm = LocalLLM(base_url=url, model_id="Qwen3-1.7B-Q4_K_M", ctx=4096)
    engine = HydraEngine(llm=llm, library=lib, memory=mem, child_mode=True)
    return engine, lib, mem


def ask_engine(question: str, llm_url: Optional[str] = None) -> Dict[str, Any]:
    _LIVE_QUESTION_ACTIVE.set()
    engine, lib, mem = build_engine(llm_url=llm_url)
    try:
        ans = engine.ask(question)
        out = ans.to_dict()
        if out.get("status") == "CANDIDATE":
            out["teacher_notice"] = "not fully sure - check with a teacher"
        return out
    finally:
        _LIVE_QUESTION_ACTIVE.clear()
        lib.db.close()
        mem.db.close()


def record_engine_feedback(
    *,
    task_type: str,
    strategy: str,
    correct: bool,
    seconds: float = 0.0,
    auth_role: str = "",
    teacher_pin: str = "",
    client_key: str = "local",
    pin_file: Optional[pathlib.Path] = None,
    memory_db: Optional[pathlib.Path] = None,
    library_db: Optional[pathlib.Path] = None,
    corrections_file: Optional[pathlib.Path] = None,
    question: str = "",
    wrong_answer: str = "",
    correct_answer: str = "",
    solution: str = "",
) -> Dict[str, Any]:
    """Server-side trust gate: `signal_source` is derived strictly from `auth_role`, never client body."""
    if auth_role not in ("teacher", "benchmark"):
        raise PermissionError("Feedback rejected: teacher role authentication required.")
    if auth_role == "teacher":
        verify_teacher_pin(teacher_pin, client_key=client_key, pin_file=pin_file)
        server_signal_source = "teacher_thumbs"
    else:
        server_signal_source = "benchmark_key"

    if not task_type or not strategy:
        raise ValueError("task_type and strategy are required")
    mem = Memory(str(memory_db or ENGINE_MEMORY_DB))
    correction_saved = False
    try:
        mem.record(task_type, strategy, bool(correct), float(seconds))
        s = mem.stats(task_type, strategy)

        q_clean = question.strip()
        ans_clean = correct_answer.strip()
        sol_clean = solution.strip()
        if not correct and (ans_clean or sol_clean):
            corr_path = pathlib.Path(corrections_file or TEACHER_CORRECTIONS_FILE)
            corr_path.parent.mkdir(parents=True, exist_ok=True)
            entry = {
                "timestamp": time.time(),
                "signal_source": "teacher_correction",
                "task_type": task_type,
                "strategy": strategy,
                "question": q_clean,
                "wrong_answer": wrong_answer.strip(),
                "correct_answer": ans_clean,
                "solution": sol_clean,
            }
            with corr_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

            lib_path = pathlib.Path(library_db or ENGINE_LIBRARY_DB)
            lib_path.parent.mkdir(parents=True, exist_ok=True)
            lib = Library(str(lib_path))
            try:
                _ensure_library_indexed(lib)
                heading = f"Teacher Correction ({task_type}): {q_clean[:100] or strategy}"
                chunk_text = (
                    f"Question: {q_clean}\n"
                    f"Correct Answer: {ans_clean}\n"
                    f"Teacher Solution & Method:\n{sol_clean}"
                ).strip()
                lib.db.execute(
                    "INSERT INTO chunks VALUES(?,?,?)",
                    ("teacher_correction", heading, chunk_text),
                )
                lib.db.commit()
                correction_saved = True
            finally:
                lib.db.close()

        return {
            "recorded": True,
            "correction_saved": correction_saved,
            "signal_source": server_signal_source,
            "task_type": task_type,
            "strategy": strategy,
            "stats": {"successes": s[0], "failures": s[1], "total_seconds": s[2]},
        }
    finally:
        mem.db.close()


class UploadValidationError(ValueError):
    """Raised when an uploaded book file violates size, extension, or path rules."""


def validate_book_upload(
    filename: str,
    content_bytes: bytes,
    *,
    uploads_dir: Optional[pathlib.Path] = None,
    max_bytes: int = MAX_BOOK_UPLOAD_BYTES,
) -> tuple[pathlib.Path, str]:
    """Enforce max size, .md/.txt extension, sanitized filename, and no path traversal."""
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        raise UploadValidationError("Invalid filename or path traversal detected.")
    raw_name = pathlib.Path(filename).name
    ext = pathlib.Path(raw_name).suffix.lower()
    if ext not in ALLOWED_BOOK_EXTENSIONS:
        raise UploadValidationError(f"Unsupported file extension '{ext}'; only .md and .txt allowed.")
    if len(content_bytes) > max_bytes:
        raise UploadValidationError(f"Upload size {len(content_bytes)} bytes exceeds max {max_bytes} bytes.")
    safe_stem = re.sub(r"[^A-Za-z0-9_-]", "_", pathlib.Path(raw_name).stem).strip("_") or "book"
    safe_name = f"{safe_stem}_{uuid.uuid4().hex[:8]}{ext}"
    base_dir = pathlib.Path(uploads_dir or UPLOADS_DIR).resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    target = (base_dir / safe_name).resolve()
    if target.parent != base_dir:
        raise UploadValidationError("Resolved path escapes uploads directory.")
    text = content_bytes.decode("utf-8")
    target.write_bytes(content_bytes)
    return target, text


class BookJobManager:
    """Runs book learning asynchronously in a background thread, pausing for live questions."""

    def __init__(self) -> None:
        self._jobs: Dict[str, Dict[str, Any]] = {}
        self._cancel_flags: Dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def start_job(
        self,
        *,
        meta: Dict[str, Any],
        filename: str,
        content_bytes: bytes,
        teacher_pin: str,
        client_key: str = "local",
        pin_file: Optional[pathlib.Path] = None,
        books_db: Optional[pathlib.Path] = None,
        uploads_dir: Optional[pathlib.Path] = None,
        reports_dir: Optional[pathlib.Path] = None,
        llm_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        verify_teacher_pin(teacher_pin, client_key=client_key, pin_file=pin_file)
        saved_path, text = validate_book_upload(filename, content_bytes, uploads_dir=uploads_dir)
        job_id = f"BOOKJOB-{uuid.uuid4().hex[:8].upper()}"
        cancel_ev = threading.Event()
        job_info = {
            "job_id": job_id,
            "status": "QUEUED",
            "title": meta.get("title", saved_path.name),
            "saved_path": str(saved_path),
            "progress": ["Queued book learning job"],
            "report": None,
            "report_path": None,
            "error": "",
            "started_at": time.time(),
        }
        with self._lock:
            self._jobs[job_id] = job_info
            self._cancel_flags[job_id] = cancel_ev

        def _worker() -> None:
            with self._lock:
                job_info["status"] = "RUNNING"
            db_path = pathlib.Path(books_db or ENGINE_BOOKS_DB)
            db_path.parent.mkdir(parents=True, exist_ok=True)
            shelf = BookShelf(str(db_path))
            try:
                def _log(*args: Any) -> None:
                    line = " ".join(str(a) for a in args)
                    with self._lock:
                        job_info["progress"].append(line)
                        if _LIVE_QUESTION_ACTIVE.is_set():
                            job_info["status"] = "PAUSED_FOR_LIVE_QUESTION"
                        elif not cancel_ev.is_set():
                            job_info["status"] = "RUNNING"

                url = llm_url or os.environ.get("LLAMACPP_BASE_URL", "http://127.0.0.1:8080")
                learner = BookLearner(
                    shelf,
                    LocalLLM(base_url=url, model_id="Qwen3-1.7B-Q4_K_M", ctx=4096),
                    log=_log,
                    should_pause=lambda: _LIVE_QUESTION_ACTIVE.is_set(),
                    should_cancel=lambda: cancel_ev.is_set(),
                )
                rep = learner.learn(meta, text)
                rdir = pathlib.Path(reports_dir or REPORTS_DIR)
                rdir.mkdir(parents=True, exist_ok=True)
                rpath = rdir / f"book_{rep['book_id']}.json"
                rpath.write_text(json.dumps(rep, indent=2, default=str), encoding="utf-8")
                with self._lock:
                    job_info["status"] = "COMPLETED"
                    job_info["report"] = rep
                    job_info["report_path"] = str(rpath)
                    job_info["progress"].append(f"Completed: status={rep['status']}, examples={rep['examples_learned']}")
            except InterruptedError:
                with self._lock:
                    job_info["status"] = "CANCELLED"
                    job_info["progress"].append("Cancelled by teacher")
            except Exception as exc:
                with self._lock:
                    job_info["status"] = "FAILED"
                    job_info["error"] = str(exc)
            finally:
                shelf.db.close()

        threading.Thread(target=_worker, daemon=True).start()
        return {"job_id": job_id, "status": "QUEUED", "saved_path": str(saved_path)}

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            j = self._jobs.get(job_id)
            return dict(j, progress=list(j["progress"])) if j else None

    def cancel_job(
        self,
        job_id: str,
        *,
        teacher_pin: str,
        client_key: str = "local",
        pin_file: Optional[pathlib.Path] = None,
    ) -> Dict[str, Any]:
        verify_teacher_pin(teacher_pin, client_key=client_key, pin_file=pin_file)
        with self._lock:
            ev = self._cancel_flags.get(job_id)
            if not ev:
                raise KeyError(f"Unknown job_id: {job_id}")
            ev.set()
            return {"job_id": job_id, "cancelling": True}


book_job_manager = BookJobManager()
