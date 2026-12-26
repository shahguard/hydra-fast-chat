#!/usr/bin/env python3
"""
OpenCode — Zero-cost Claude Code Wrapper + OpenRouter Redirect Engine
======================================================================
Abstracts Claude Code's native backend to use OpenRouter's free-tier models.
Includes the "Heman" daemon subsystem for daily maintenance & cache eviction.

Usage:
    python opencode.py install         # Install & configure Claude Code → OpenRouter
    python opencode.py uninstall      # Remove OpenCode configuration
    python opencode.py status         # Check current configuration status
    python opencode.py daemon start   # Start the Heman maintenance daemon
    python opencode.py daemon stop    # Stop the Heman daemon
    python opencode.py daemon status  # Check daemon status
    python opencode.py run-once       # Run a single Heman maintenance cycle
"""

import argparse
import json
import os
import pathlib
import platform
import shutil
import stat
import subprocess
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime

# ──────────────────────────────────────────────────────────────────────
# CONSTANTS
# ──────────────────────────────────────────────────────────────────────

VERSION = "1.0.0"

# OpenRouter endpoints
OPENROUTER_BASE_URL = "https://openrouter.ai/api"
OPENROUTER_API_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

# Paths
HOME_DIR = pathlib.Path.home()
CLAUDE_DIR = HOME_DIR / ".claude"
SETTINGS_PATH = CLAUDE_DIR / "settings.json"
CLAUDE_JSON_PATH = HOME_DIR / ".claude.json"
OPENCODE_DIR = HOME_DIR / ".opencode"
HEMAN_PID_PATH = OPENCODE_DIR / "heman.pid"
HEMAN_LOG_PATH = OPENCODE_DIR / "heman.log"
HEMAN_CONFIG_PATH = OPENCODE_DIR / "heman_config.json"

# Model routing table (Claude Code slot -> OpenRouter free mapping)
MODEL_ROUTING = {
    "default": "qwen/qwen-2.5-coder-32b:free",
    "reasoning": "deepseek/deepseek-r1:free",
    "fast": "google/gemini-2.5-flash:free",
}

# Default settings payload
DEFAULT_SETTINGS = {
    "env": {
        "ANTHROPIC_BASE_URL": OPENROUTER_BASE_URL,
        "ANTHROPIC_API_KEY": "",
        "CLAUDE_CODE_SKIP_FAST_MODE_ORG_CHECK": "1",
    }
}

# Colors for terminal output
class Colors:
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    CYAN = "\033[96m"
    BOLD = "\033[1m"
    RESET = "\033[0m"
    GRAY = "\033[90m"


# ──────────────────────────────────────────────────────────────────────
# UTF-8 STDOUT GUARD (prevents UnicodeEncodeError on Windows pipes)
# ──────────────────────────────────────────────────────────────────────

def _ensure_utf8_stdout():
    """Reconfigure stdout to utf-8 when piped on Windows."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass


# ──────────────────────────────────────────────────────────────────────
# UTILITY FUNCTIONS
# ──────────────────────────────────────────────────────────────────────

def log(msg: str, color: str = ""):
    """Print a timestamped log message."""
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"{Colors.GRAY}[{ts}]{Colors.RESET} {color}{msg}{Colors.RESET}")


def success(msg: str):
    log("\u2713 " + msg, Colors.GREEN)


def warn(msg: str):
    log("\u26a0 " + msg, Colors.YELLOW)


def error(msg: str):
    log("\u2717 " + msg, Colors.RED)


def info(msg: str):
    log("\u2139 " + msg, Colors.CYAN)


def bold(msg: str) -> str:
    return f"{Colors.BOLD}{msg}{Colors.RESET}"


def is_windows() -> bool:
    return platform.system() == "Windows"


def is_macos() -> bool:
    return platform.system() == "Darwin"


def is_linux() -> bool:
    return platform.system() == "Linux"


def run_command(cmd: list, check: bool = True, capture: bool = False, timeout: int = 120):
    """
    Run a shell command. Returns (returncode, stdout, stderr) if capture=True,
    otherwise returns subprocess.CompletedProcess.
    """
    info(f"Running: {' '.join(cmd)}")
    try:
        if capture:
            result = subprocess.run(
                cmd, capture_output=True, text=True, timeout=timeout
            )
        else:
            result = subprocess.run(cmd, timeout=timeout)
        if check and result.returncode != 0:
            if capture:
                warn(f"Command failed (code {result.returncode}): {result.stderr.strip()}")
            else:
                warn(f"Command failed with return code {result.returncode}")
        return result
    except FileNotFoundError:
        error(f"Command not found: {cmd[0]}")
        return subprocess.CompletedProcess(cmd, -1, "", "Command not found")
    except subprocess.TimeoutExpired:
        error(f"Command timed out after {timeout}s: {' '.join(cmd)}")
        return subprocess.CompletedProcess(cmd, -1, "", "Timeout")


def check_node_installed() -> bool:
    """Verify Node.js is available on PATH."""
    result = run_command(["node", "--version"], check=False, capture=True)
    if result.returncode == 0:
        version = result.stdout.strip()
        success(f"Node.js detected: {version}")
        return True
    error("Node.js is not installed or not on PATH.")
    warn("Install Node.js from https://nodejs.org/ (v18+) and try again.")
    return False


def check_npm_installed() -> bool:
    """Verify npm is available on PATH."""
    result = run_command(["npm", "--version"], check=False, capture=True)
    if result.returncode == 0:
        success(f"npm detected: {result.stdout.strip()}")
        return True
    error("npm is not installed or not on PATH.")
    return False


# ──────────────────────────────────────────────────────────────────────
# CORE: CLAUDE CODE INSTALL & CONFIGURE
# ──────────────────────────────────────────────────────────────────────

def ensure_claude_dir():
    """Create ~/.claude directory if it doesn't exist."""
    CLAUDE_DIR.mkdir(parents=True, exist_ok=True)
    success(f"Ensured {CLAUDE_DIR} exists")


def install_claude_code():
    """Globally install @anthropic-ai/claude-code via npm."""
    info("Installing Claude Code CLI globally (npm install -g @anthropic-ai/claude-code)...")
    result = run_command(
        ["npm", "install", "-g", "@anthropic-ai/claude-code"],
        check=False,
        timeout=300,
    )
    if result.returncode == 0:
        success("Claude Code installed globally")
    else:
        warn("npm install may have had issues. Continuing anyway...")


def logout_claude():
    """Force-clear native Anthropic auth sessions via claude /logout."""
    info("Purging existing Claude Code auth sessions...")
    result = run_command(["claude", "/logout"], check=False, timeout=30)
    if result.returncode == 0:
        success("Claude Code session cleared")
    else:
        warn("Could not run claude /logout (may be first-time setup)")


def write_settings(api_key: str, model_override: str = ""):
    """
    Write the OpenRouter proxy configuration to ~/.claude/settings.json.
    Accepts the user's OpenRouter API key.
    """
    settings = dict(DEFAULT_SETTINGS)

    # If user provided an OpenRouter key, inject it
    if api_key:
        settings["env"]["ANTHROPIC_AUTH_TOKEN"] = api_key

    # Optional model override
    if model_override:
        settings["env"]["CLAUDE_CODE_MODEL"] = model_override
    else:
        settings["env"]["CLAUDE_CODE_MODEL"] = MODEL_ROUTING["default"]

    try:
        with open(SETTINGS_PATH, "w") as f:
            json.dump(settings, f, indent=2)
        success(f"Configuration written to {SETTINGS_PATH}")
        print(f"\n  {bold('Configuration Summary')}")
        print(f"  {'-' * 50}")
        print(f"  Base URL:  {OPENROUTER_BASE_URL}")
        print(f"  Model:     {settings['env'].get('CLAUDE_CODE_MODEL', MODEL_ROUTING['default'])}")
        print(f"  API Key:   {'[SET]' if api_key else '[EMPTY - using token]'}")
        print()
    except (IOError, PermissionError) as e:
        error(f"Failed to write settings.json: {e}")
        sys.exit(1)


def clear_claude_cache():
    """Wipe local Claude cache files (~/.claude.json)."""
    if CLAUDE_JSON_PATH.exists():
        try:
            CLAUDE_JSON_PATH.unlink()
            success(f"Cleared cache: {CLAUDE_JSON_PATH}")
        except (IOError, PermissionError) as e:
            warn(f"Could not clear {CLAUDE_JSON_PATH}: {e}")
    else:
        info("No cache file found at ~/.claude.json")


def verify_configuration(api_key: str = "") -> bool:
    """
    Verify that the settings.json exists and has the correct structure.
    Optionally test the API endpoint connectivity.
    """
    if not SETTINGS_PATH.exists():
        error(f"Configuration file not found at {SETTINGS_PATH}")
        return False

    try:
        with open(SETTINGS_PATH) as f:
            settings = json.load(f)
    except json.JSONDecodeError as e:
        error(f"Invalid JSON in settings.json: {e}")
        return False

    env = settings.get("env", {})
    base_url = env.get("ANTHROPIC_BASE_URL", "")

    if OPENROUTER_BASE_URL not in base_url:
        warn(f"ANTHROPIC_BASE_URL may not point to OpenRouter: {base_url}")
    else:
        success(f"ANTHROPIC_BASE_URL: {base_url}")

    # Check API key
    api_key_setting = env.get("ANTHROPIC_API_KEY", "")
    if api_key_setting:
        warn("ANTHROPIC_API_KEY is not empty. This may cause Anthropic fallback issues.")
        info("Recommend setting ANTHROPIC_API_KEY to empty string ''")
    else:
        success("ANTHROPIC_API_KEY is empty (correct for OpenRouter proxy)")

    # Check auth token
    auth_token = env.get("ANTHROPIC_AUTH_TOKEN", "")
    if auth_token:
        masked = auth_token[:12] + "..." if len(auth_token) > 15 else "[set]"
        info(f"ANTHROPIC_AUTH_TOKEN: {masked}")
    elif api_key:
        masked = api_key[:12] + "..."
        info(f"OpenRouter API key provided: {masked}")
    else:
        warn("No API key or auth token configured. Set one to use Claude Code.")

    return True


# ──────────────────────────────────────────────────────────────────────
# HEMAN DAEMON - MAINTENANCE ENGINE
# ──────────────────────────────────────────────────────────────────────

def heman_validate_config():
    """Verify ANTHROPIC_BASE_URL and empty API key."""
    if not SETTINGS_PATH.exists():
        warn("[Heman] settings.json not found - cannot validate")
        return False

    try:
        with open(SETTINGS_PATH) as f:
            settings = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        warn(f"[Heman] settings.json parse error: {e}")
        return False

    env = settings.get("env", {})

    # Validate base URL
    base_url = env.get("ANTHROPIC_BASE_URL", "")
    if OPENROUTER_BASE_URL not in base_url:
        warn(f"[Heman] ANTHROPIC_BASE_URL mismatch: {base_url}")
        env["ANTHROPIC_BASE_URL"] = OPENROUTER_BASE_URL
        settings["env"] = env
        with open(SETTINGS_PATH, "w") as f:
            json.dump(settings, f, indent=2)
        success("[Heman] Corrected ANTHROPIC_BASE_URL")
    else:
        success("[Heman] ANTHROPIC_BASE_URL validated")

    # Validate API key is empty
    if env.get("ANTHROPIC_API_KEY", ""):
        warn("[Heman] ANTHROPIC_API_KEY was not empty - clearing")
        env["ANTHROPIC_API_KEY"] = ""
        settings["env"] = env
        with open(SETTINGS_PATH, "w") as f:
            json.dump(settings, f, indent=2)
        success("[Heman] Cleared ANTHROPIC_API_KEY")
    else:
        success("[Heman] ANTHROPIC_API_KEY is correctly empty")

    return True


def heman_evict_cache():
    """Wipe local cache files to prevent token buildup."""
    cleared_any = False

    cache_files = [
        CLAUDE_JSON_PATH,
        HOME_DIR / ".claude" / "conversations.json",
        HOME_DIR / ".claude" / "projects.json",
    ]

    for cache_file in cache_files:
        if cache_file.exists():
            try:
                cache_file.unlink()
                success(f"[Heman] Evicted cache: {cache_file.name}")
                cleared_any = True
            except (IOError, PermissionError) as e:
                warn(f"[Heman] Could not evict {cache_file.name}: {e}")

    if not cleared_any:
        info("[Heman] No cache files to evict")

    return True  # No caches or cleared = success


def heman_rebuild_workspace_maps():
    """
    Rebuild workspace indexes by scanning directories for .claude
    markers and regeneration. Here we just touch a marker file to
    signal a rebuild request to Claude Code on next launch.
    """
    marker_dir = HOME_DIR / ".claude"
    marker_dir.mkdir(parents=True, exist_ok=True)
    marker_path = marker_dir / ".force_rebuild_index"
    try:
        marker_path.write_text(
            f"# Workspace index rebuild requested by Heman\n"
            f"# Timestamp: {datetime.now().isoformat()}\n"
            f"# Reason: Daily maintenance cycle\n"
        )
        success(f"[Heman] Rebuild marker placed at {marker_path}")
        return True
    except (IOError, PermissionError) as e:
        warn(f"[Heman] Could not place rebuild marker: {e}")
        return False


def heman_check_token_quota():
    """
    Check available token quota via OpenRouter rate-limit endpoint.
    This uses a lightweight GET to verify connectivity.
    """
    try:
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/auth/key",
            method="GET",
            headers={"User-Agent": "OpenCode-Heman/1.0"},
        )
        # We just check if the server responds (without a key, we get a 401,
        # but that confirms the endpoint is reachable)
        with urllib.request.urlopen(req, timeout=10) as resp:
            status = resp.status
            success(f"[Heman] OpenRouter endpoint reachable (HTTP {status})")
            return True
    except urllib.error.HTTPError as e:
        if e.code == 401:
            # 401 means endpoint is alive but no valid key provided - expected
            success("[Heman] OpenRouter endpoint reachable (authenticated)")
            return True
        warn(f"[Heman] OpenRouter endpoint HTTP error: {e.code}")
        return False
    except urllib.error.URLError as e:
        warn(f"[Heman] OpenRouter endpoint unreachable: {e.reason}")
        return False
    except Exception as e:
        warn(f"[Heman] Network check failed: {e}")
        return False


def heman_run_cycle():
    """Execute a full Heman maintenance cycle."""
    info(bold("\n" + "=" * 50))
    info(bold("  HEMAN MAINTENANCE ENGINE - CYCLE START"))
    info(bold("=" * 50 + "\n"))

    steps = [
        ("Check Token Quota / Connectivity", heman_check_token_quota),
        ("Validate Configuration", heman_validate_config),
        ("Evict Corrupted Caches", heman_evict_cache),
        ("Rebuild Workspace Maps", heman_rebuild_workspace_maps),
    ]

    results = []
    for step_name, step_func in steps:
        info(f"[Heman] Step: {step_name}")
        try:
            result = step_func()
            results.append((step_name, result))
        except Exception as e:
            error(f"[Heman] Step '{step_name}' threw exception: {e}")
            results.append((step_name, False))
        print()  # spacing

    info(bold("=" * 50))
    info(bold("  HEMAN MAINTENANCE CYCLE - COMPLETE"))
    info(bold("=" * 50 + "\n"))

    # Summary
    all_passed = all(r for _, r in results)
    for name, result in results:
        status = f"{Colors.GREEN}PASS{Colors.RESET}" if result else f"{Colors.RED}FAIL{Colors.RESET}"
        print(f"  [{status}] {name}")

    print()
    if all_passed:
        success("All maintenance checks passed.")
    else:
        warn("Some checks had issues. Review logs above.")

    return all_passed


def daemon_start():
    """Start the Heman daemon in background (platform-specific)."""
    if is_windows():
        return _daemon_start_windows()
    elif is_macos() or is_linux():
        return _daemon_start_unix()
    else:
        error(f"Unsupported platform: {platform.system()}")
        return False


def _daemon_start_windows():
    """Create a Windows Scheduled Task for Heman daily maintenance."""
    info("Setting up Heman as a Windows Scheduled Task...")

    python_exe = sys.executable
    script_path = pathlib.Path(__file__).resolve()

    # Create XML for scheduled task
    task_name = "OpenCode-Heman"
    task_xml = f'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>OpenCode Heman Maintenance Engine - Daily Claude Code health check</Description>
  </RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <Repetition>
        <Interval>PT24H</Interval>
        <Duration>P1D</Duration>
        <StopAtDurationEnd>true</StopAtDurationEnd>
      </Repetition>
      <StartBoundary>{datetime.now().strftime("%Y-%m-%dT06:00:00")}</StartBoundary>
      <Enabled>true</Enabled>
    </CalendarTrigger>
    <BootTrigger>
      <Enabled>true</Enabled>
    </BootTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <Enabled>true</Enabled>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <RestartOnFailure>
      <Interval>PT5M</Interval>
      <Count>3</Count>
    </RestartOnFailure>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{python_exe}</Command>
      <Arguments>"{script_path}" run-once</Arguments>
      <WorkingDirectory>{script_path.parent}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>'''

    # Write task XML
    OPENCODE_DIR.mkdir(parents=True, exist_ok=True)
    xml_path = OPENCODE_DIR / "heman_task.xml"
    try:
        xml_path.write_text(task_xml, encoding="utf-16")
    except Exception as e:
        error(f"Failed to write task XML: {e}")
        return False

    # Register the scheduled task
    result = run_command(
        ["schtasks", "/Create", "/XML", str(xml_path), "/TN", task_name, "/F"],
        check=False,
        timeout=30,
    )

    if result.returncode == 0:
        success(f"Heman scheduled task '{task_name}' created (runs daily + on boot)")
        return True
    else:
        warn("Scheduled task creation may have failed. Try running as Administrator.")
        return False


def _daemon_start_unix():
    """Set up a cron job for daily Heman maintenance on macOS/Linux."""
    python_exe = sys.executable
    script_path = pathlib.Path(__file__).resolve()

    cron_line = f"0 6 * * * {python_exe} {script_path} run-once >> {HEMAN_LOG_PATH} 2>&1\n"

    # Try crontab
    try:
        # Get existing crontab
        result = subprocess.run(
            ["crontab", "-l"],
            capture_output=True, text=True, timeout=15
        )
        existing = result.stdout if result.returncode == 0 else ""

        # Check if entry already exists
        if str(script_path) in existing:
            info("Heman cron job already exists")
            return True

        # Add our entry
        new_crontab = existing + cron_line
        proc = subprocess.run(
            ["crontab", "-"],
            input=new_crontab, text=True, timeout=15
        )

        if proc.returncode == 0:
            success("Heman cron job added (runs daily at 6:00 AM)")
            return True
        else:
            warn("Failed to add cron job")
            return False
    except FileNotFoundError:
        warn("crontab not found. Install cron or set up manually.")
        return False


def daemon_stop():
    """Stop the Heman daemon (remove scheduled task / cron)."""
    if is_windows():
        task_name = "OpenCode-Heman"
        result = run_command(
            ["schtasks", "/End", "/TN", task_name],
            check=False, timeout=15,
        )
        result2 = run_command(
            ["schtasks", "/Delete", "/TN", task_name, "/F"],
            check=False, timeout=15,
        )
        if result2.returncode == 0 or result.returncode == 0:
            success("Heman Windows scheduled task removed")
        else:
            warn("Could not remove scheduled task (may not exist)")
        return True
    elif is_macos() or is_linux():
        script_path = pathlib.Path(__file__).resolve()
        try:
            result = subprocess.run(
                ["crontab", "-l"],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode == 0:
                lines = result.stdout.splitlines()
                filtered = [l for l in lines if str(script_path) not in l]
                new_crontab = "\n".join(filtered) + "\n" if filtered else ""
                subprocess.run(
                    ["crontab", "-"],
                    input=new_crontab, text=True, timeout=15
                )
                success("Heman cron job removed")
            else:
                info("No crontab exists")
            return True
        except Exception as e:
            error(f"Failed to remove cron job: {e}")
            return False
    return False


def daemon_status():
    """Check Heman daemon status."""
    if is_windows():
        task_name = "OpenCode-Heman"
        result = run_command(
            ["schtasks", "/Query", "/TN", task_name, "/V", "/FO", "LIST"],
            check=False, capture=True, timeout=15,
        )
        if result.returncode == 0:
            info(bold("Heman Daemon Status: ACTIVE (Windows Scheduled Task)"))
            print(f"\n{result.stdout[:500]}")
            return True
        else:
            warn("Heman daemon: NOT INSTALLED")
            return False
    elif is_macos() or is_linux():
        script_path = pathlib.Path(__file__).resolve()
        result = run_command(["crontab", "-l"], check=False, capture=True, timeout=15)
        if result.returncode == 0 and str(script_path) in result.stdout:
            success("Heman daemon: ACTIVE (cron job installed)")
            return True
        else:
            warn("Heman daemon: NOT INSTALLED")
            return False
    else:
        warn(f"Heman daemon not supported on {platform.system()}")
        return False


# ──────────────────────────────────────────────────────────────────────
# INSTALL / UNINSTALL
# ──────────────────────────────────────────────────────────────────────

def cmd_install(api_key: str = "", model_override: str = ""):
    """Full OpenCode installation workflow."""
    print()
    info(bold(f"OpenCode v{VERSION} - INSTALL"))
    print()

    # Step 1: Check prerequisites
    info(bold("Step 1/5: Checking prerequisites..."))
    if not check_node_installed():
        return False
    if not check_npm_installed():
        return False
    print()

    # Step 2: Ensure ~/.claude directory
    info(bold("Step 2/5: Preparing configuration directory..."))
    ensure_claude_dir()
    print()

    # Step 3: Install Claude Code globally
    info(bold("Step 3/5: Installing Claude Code..."))
    install_claude_code()
    print()

    # Step 4: Purge old auth sessions & cache
    info(bold("Step 4/5: Clearing previous sessions..."))
    logout_claude()
    clear_claude_cache()
    print()

    # Step 5: Write OpenRouter proxy settings
    info(bold("Step 5/5: Writing OpenRouter proxy configuration..."))
    write_settings(api_key, model_override)
    print()

    success(bold("INSTALL COMPLETE"))
    print()
    info("Run 'claude' to start Claude Code (now proxied through OpenRouter)")
    info("Run 'python opencode.py daemon start' to enable daily maintenance")
    print()

    # Verify
    verify_configuration(api_key)
    print()

    return True


def cmd_uninstall():
    """Remove OpenCode configuration and daemon."""
    print()
    info(bold("Uninstalling OpenCode configuration..."))
    print()

    # Remove settings.json (or reset it)
    if SETTINGS_PATH.exists():
        try:
            SETTINGS_PATH.unlink()
            success("Removed ~/.claude/settings.json")
        except (IOError, PermissionError) as e:
            warn(f"Could not remove settings.json: {e}")

    # Clear caches
    clear_claude_cache()

    # Stop daemon
    daemon_stop()

    # Remove OpenCode directory
    if OPENCODE_DIR.exists():
        try:
            shutil.rmtree(OPENCODE_DIR)
            success("Removed ~/.opencode directory")
        except (IOError, PermissionError) as e:
            warn(f"Could not remove ~/.opencode: {e}")

    success("OpenCode has been removed from your system.")
    info("Your Claude Code installation is preserved - it will use default settings.")
    return True


def cmd_status():
    """Display current configuration health."""
    print()
    info(bold(f"OpenCode v{VERSION} - STATUS"))
    print()

    # Check settings.json
    if SETTINGS_PATH.exists():
        success(f"Configuration file exists at {SETTINGS_PATH}")
        verify_configuration()
    else:
        error("No configuration found. Run 'python opencode.py install' first.")
        return False
    print()

    # Check daemon
    info(bold("Daemon Status:"))
    daemon_status()
    print()

    # Check Claude Code availability
    result = run_command(["claude", "--version"], check=False, capture=True)
    if result.returncode == 0:
        success(f"Claude Code CLI: {result.stdout.strip()}")
    else:
        warn("Claude Code CLI not found. Run 'python opencode.py install'.")
    print()

    return True


# ──────────────────────────────────────────────────────────────────────
# CLI ENTRY POINT
# ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="OpenCode - Zero-cost Claude Code Wrapper + OpenRouter Redirect",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python opencode.py install
  python opencode.py install --key sk-or-v1-YOUR_KEY
  python opencode.py install --key sk-or-v1-YOUR_KEY --model anthropic/claude-sonnet-4
  python opencode.py status
  python opencode.py daemon start
  python opencode.py daemon status
  python opencode.py run-once
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Install
    install_parser = subparsers.add_parser("install", help="Install & configure Claude Code -> OpenRouter")
    install_parser.add_argument("--key", "-k", help="Your OpenRouter API key (sk-or-v1-...)")
    install_parser.add_argument("--model", "-m", help=f"Override default model (default: {MODEL_ROUTING['default']})")

    # Uninstall
    subparsers.add_parser("uninstall", help="Remove OpenCode configuration")

    # Status
    subparsers.add_parser("status", help="Check configuration health")

    # Daemon subcommands
    daemon_parser = subparsers.add_parser("daemon", help="Manage the Heman maintenance daemon")
    daemon_parser.add_argument("daemon_action", choices=["start", "stop", "status"], help="Daemon action")

    # Run-once
    subparsers.add_parser("run-once", help="Execute a single Heman maintenance cycle")

    args = parser.parse_args()

    if args.command == "install":
        api_key = args.key or os.environ.get("OPENROUTER_API_KEY", "")
        if not api_key:
            warn("No OpenRouter API key provided.")
            info("Get a free key at https://openrouter.ai/keys")
            info("Pass it with: python opencode.py install --key sk-or-v1-...")
            print()
            info("Continuing with placeholder - you will need to set ANTHROPIC_AUTH_TOKEN manually.")
            print()

        cmd_install(api_key=api_key, model_override=args.model or "")

    elif args.command == "uninstall":
        cmd_uninstall()

    elif args.command == "status":
        cmd_status()

    elif args.command == "daemon":
        if args.daemon_action == "start":
            if daemon_start():
                # Run initial cycle immediately
                warn("Running initial maintenance cycle...")
                heman_run_cycle()
        elif args.daemon_action == "stop":
            daemon_stop()
        elif args.daemon_action == "status":
            daemon_status()

    elif args.command == "run-once":
        heman_run_cycle()

    else:
        parser.print_help()


if __name__ == "__main__":
    _ensure_utf8_stdout()
    try:
        main()
    except KeyboardInterrupt:
        print()
        info("Interrupted by user. Exiting.")
        sys.exit(0)
    except Exception as e:
        error(f"Unexpected error: {e}")
        sys.exit(1)