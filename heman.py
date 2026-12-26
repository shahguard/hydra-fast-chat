#!/usr/bin/env python3
"""
Heman — Maintenance Engine for OpenCode / Claude Code
======================================================
Standalone daemon module that handles daily maintenance operations:
- Token quota / connectivity checks
- Configuration validation (ANTHROPIC_BASE_URL, API key sanitation)
- Cache eviction (corrupted .claude.json, conversation caches)
- Workspace map rebuilding

Can be imported as a module or run directly:
    python heman.py              # Single maintenance cycle
    python heman.py --watch      # Watch mode (run every 24h)
    python heman.py --validate   # Validate config only
"""

import json
import os
import pathlib
import platform
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime

# ──────────────────────────────────────────────────────────────────────
# CONSTANTS
# ──────────────────────────────────────────────────────────────────────

VERSION = "1.0.0"
OPENROUTER_BASE_URL = "https://openrouter.ai/api"

HOME_DIR = pathlib.Path.home()
CLAUDE_DIR = HOME_DIR / ".claude"
SETTINGS_PATH = CLAUDE_DIR / "settings.json"
CLAUDE_JSON_PATH = HOME_DIR / ".claude.json"


def _ensure_utf8_stdout():
    """Reconfigure stdout to utf-8 when piped on Windows."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


class Colors:
    """Terminal color codes."""
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"
    GRAY = "\033[90m"


def _ts() -> str:
    return datetime.now().strftime("%H:%M:%S")


def log(msg: str, color: str = ""):
    print(f"{Colors.GRAY}[{_ts()}]{Colors.RESET} {color}{msg}{Colors.RESET}")


def ok(msg: str):
    log(f"✓ {msg}", Colors.GREEN)


def warn(msg: str):
    log(f"⚠ {msg}", Colors.YELLOW)


def fail(msg: str):
    log(f"✗ {msg}", Colors.RED)


def info(msg: str):
    log(f"ℹ {msg}", Colors.CYAN)


# ──────────────────────────────────────────────────────────────────────
# CORE MAINTENANCE STEPS
# ──────────────────────────────────────────────────────────────────────

def check_connectivity() -> bool:
    """Verify OpenRouter API endpoint is reachable."""
    info("[Heman] Checking OpenRouter connectivity...")
    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/auth/key",
            method="GET",
            headers={"User-Agent": "OpenCode-Heman/1.0"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            ok(f"OpenRouter endpoint reachable (HTTP {resp.status})")
            return True
    except urllib.error.HTTPError as e:
        if e.code == 401:
            ok("OpenRouter endpoint reachable (authenticated — 401 expected without key)")
            return True
        warn(f"OpenRouter HTTP error: {e.code} {e.reason}")
        return False
    except urllib.error.URLError as e:
        warn(f"OpenRouter unreachable: {e.reason}")
        return False
    except Exception as e:
        warn(f"Connectivity check failed: {e}")
        return False


def validate_config() -> bool:
    """
    Verify ~/.claude/settings.json has correct OpenRouter proxy settings.
    Auto-corrects:
      - ANTHROPIC_BASE_URL must point to OpenRouter
      - ANTHROPIC_API_KEY must be empty string
    """
    info("[Heman] Validating Claude Code configuration...")

    if not SETTINGS_PATH.exists():
        warn("settings.json not found — run 'python opencode.py install' first")
        return False

    try:
        with open(SETTINGS_PATH) as f:
            settings = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        warn(f"settings.json parse error: {e}")
        return False

    env = settings.get("env", {})
    modified = False

    # 1. Validate ANTHROPIC_BASE_URL
    base_url = env.get("ANTHROPIC_BASE_URL", "")
    if OPENROUTER_BASE_URL not in base_url:
        warn(f"ANTHROPIC_BASE_URL incorrect: {base_url}")
        env["ANTHROPIC_BASE_URL"] = OPENROUTER_BASE_URL
        modified = True
    else:
        ok("ANTHROPIC_BASE_URL validated")

    # 2. Validate ANTHROPIC_API_KEY is empty
    if env.get("ANTHROPIC_API_KEY", ""):
        warn("ANTHROPIC_API_KEY was not empty — clearing to prevent Anthropic fallback")
        env["ANTHROPIC_API_KEY"] = ""
        modified = True
    else:
        ok("ANTHROPIC_API_KEY is correctly empty")

    # Write corrections if needed
    if modified:
        settings["env"] = env
        try:
            with open(SETTINGS_PATH, "w") as f:
                json.dump(settings, f, indent=2)
            ok("Configuration autocorrected")
        except (IOError, PermissionError) as e:
            fail(f"Could not write corrected config: {e}")
            return False

    return True


def evict_caches() -> bool:
    """
    Clear local Claude Code cache files that accumulate token context
    and can cause infinite loops or broken tool states.
    """
    info("[Heman] Evicting stale caches...")

    cache_targets = [
        (CLAUDE_JSON_PATH, "~/.claude.json"),
        (CLAUDE_DIR / "conversations.json", "~/.claude/conversations.json"),
        (CLAUDE_DIR / "projects.json", "~/.claude/projects.json"),
        (CLAUDE_DIR / "state.json", "~/.claude/state.json"),
    ]

    cleared = 0
    for cache_path, label in cache_targets:
        if cache_path.exists():
            try:
                cache_path.unlink()
                ok(f"Evicted: {label}")
                cleared += 1
            except (IOError, PermissionError) as e:
                warn(f"Could not evict {label}: {e}")

    if cleared == 0:
        info("No stale caches found")
        return True  # Not an error — nothing to clear

    return True


def rebuild_workspace_maps() -> bool:
    """
    Place a marker file that signals Claude Code to rebuild its
    workspace index on next launch. This helps prevent oversized
    file-tracking objects that exceed free model context limits.
    """
    info("[Heman] Requesting workspace index rebuild...")

    marker_path = CLAUDE_DIR / ".force_rebuild_index"
    try:
        CLAUDE_DIR.mkdir(parents=True, exist_ok=True)
        marker_path.write_text(
            f"# Workspace index rebuild requested by Heman Engine\n"
            f"# Timestamp: {datetime.now().isoformat()}\n"
            f"# Reason: Daily maintenance cycle — free model context optimization\n"
        )
        ok(f"Rebuild marker placed at {marker_path}")
        return True
    except (IOError, PermissionError) as e:
        warn(f"Could not place rebuild marker: {e}")
        return False


# ──────────────────────────────────────────────────────────────────────
# CYCLE ORCHESTRATOR
# ──────────────────────────────────────────────────────────────────────

REQUIRED_STEPS = [
    ("OpenRouter Connectivity", check_connectivity),
    ("Configuration Validation", validate_config),
    ("Cache Eviction", evict_caches),
    ("Workspace Map Rebuild", rebuild_workspace_maps),
]


def run_full_cycle() -> bool:
    """Execute the complete Heman maintenance cycle."""
    print()
    info("╔══════════════════════════════════════════════════╗")
    info("║     HEMAN MAINTENANCE ENGINE v%s         ║" % VERSION)
    info("╚══════════════════════════════════════════════════╝")
    print()

    results = []
    for step_name, step_func in REQUIRED_STEPS:
        info(f"── Step: {step_name} ──")
        try:
            step_ok = step_func()
            results.append((step_name, step_ok))
        except Exception as e:
            fail(f"Step '{step_name}' crashed: {e}")
            results.append((step_name, False))
        print()

    # Summary
    print("─" * 55)
    all_passed = all(r for _, r in results)
    for name, result in results:
        status_icon = f"{Colors.GREEN}PASS{Colors.RESET}" if result else f"{Colors.RED}FAIL{Colors.RESET}"
        print(f"  [{status_icon}] {name}")
    print("─" * 55)
    print()

    if all_passed:
        ok("All maintenance checks passed. Environment is healthy.")
    else:
        warn("Some checks failed. Review the log above for details.")

    return all_passed


# ──────────────────────────────────────────────────────────────────────
# COMMAND-LINE ENTRY POINT
# ──────────────────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="Heman Maintenance Engine v%s — OpenCode daily daemon" % VERSION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python heman.py                Run single maintenance cycle
  python heman.py --watch        Watch mode (re-run every 24 hours)
  python heman.py --validate     Validate configuration only
  python heman.py --evict        Evict caches only
  python heman.py --rebuild      Rebuild workspace maps only
        """,
    )

    parser.add_argument("--watch", "-w", action="store_true", help="Watch mode: repeat every 24 hours")
    parser.add_argument("--validate", action="store_true", help="Run configuration validation only")
    parser.add_argument("--evict", action="store_true", help="Run cache eviction only")
    parser.add_argument("--rebuild", action="store_true", help="Run workspace map rebuild only")
    parser.add_argument("--connectivity", action="store_true", help="Run connectivity check only")
    parser.add_argument("--interval", type=int, default=86400, help="Watch mode interval in seconds (default: 86400 = 24h)")

    args = parser.parse_args()

    # Determine which steps to run
    if args.validate:
        result = validate_config()
    elif args.evict:
        result = evict_caches()
    elif args.rebuild:
        result = rebuild_workspace_maps()
    elif args.connectivity:
        result = check_connectivity()
    else:
        result = run_full_cycle()

    # Watch mode
    if args.watch:
        interval = max(args.interval, 3600)  # minimum 1 hour
        info(f"Watch mode enabled — re-running every {interval // 3600}h")
        try:
            while True:
                time.sleep(interval)
                print()
                info(f"─── Scheduled cycle at {datetime.now().isoformat()} ───")
                run_full_cycle()
        except KeyboardInterrupt:
            print()
            info("Watch mode terminated by user.")
            sys.exit(0)

    sys.exit(0 if result else 1)


if __name__ == "__main__":
    _ensure_utf8_stdout()
    main()
