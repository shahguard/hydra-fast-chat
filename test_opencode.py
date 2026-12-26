#!/usr/bin/env python3
"""
OpenCode Smoke Test — Verifies all CLI commands parse and run without errors.
Run: python test_opencode.py
"""

import os
import subprocess
import sys

PASS = 0
FAIL = 0
TOTAL = 0


def test(name: str, cmd: list, expected_returncode: int = 0):
    global PASS, FAIL, TOTAL
    TOTAL += 1
    print(f"\n  [{name}]", flush=True)
    print(f"    $ {' '.join(cmd)}", flush=True)
    # Force utf-8 encoding for piped stdout to avoid UnicodeEncodeError on Windows
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=False,
            timeout=30,
            env=env,
        )
        rc = result.returncode
        ok = rc == expected_returncode
        out = result.stdout.decode("utf-8", errors="replace")[:300]
        err = result.stderr.decode("utf-8", errors="replace")[:300]
        if ok:
            print(f"    OK exit={rc} (expected {expected_returncode})")
            PASS += 1
        else:
            print(f"    FAIL exit={rc} (expected {expected_returncode})")
            if out.strip():
                last_line = out.strip().split("\n")[-1][:200]
                print(f"      stdout: {last_line}")
            if err.strip():
                err_line = err.strip().split("\n")[-1][:200]
                print(f"      stderr: {err_line}")
            FAIL += 1
    except FileNotFoundError as e:
        print(f"    FAIL command not found: {e}")
        FAIL += 1
    except subprocess.TimeoutExpired:
        print(f"    FAIL timed out after 30s")
        FAIL += 1
    except Exception as e:
        print(f"    FAIL exception: {e}")
        FAIL += 1


def main():
    global PASS, FAIL, TOTAL
    python = sys.executable

    print("=" * 60)
    print("  OPENC ODE SMOKE TEST SUITE")
    print("=" * 60)

    # 1. Syntax check (compile)
    print("\n-- Syntax Validation --")
    test("opencode.py syntax",
         [python, "-c",
          "import py_compile; py_compile.compile('opencode.py', doraise=True)"])
    test("heman.py syntax",
         [python, "-c",
          "import py_compile; py_compile.compile('heman.py', doraise=True)"])

    # 2. Help output
    print("\n-- Help Outputs --")
    test("opencode.py (no args)", [python, "opencode.py"])
    test("opencode.py --help", [python, "opencode.py", "--help"])
    test("opencode.py install --help", [python, "opencode.py", "install", "--help"])
    test("opencode.py daemon --help", [python, "opencode.py", "daemon", "--help"])
    test("heman.py --help", [python, "heman.py", "--help"])

    # 3. opencode.py subcommands (safe - no side effects)
    print("\n-- opencode.py Subcommands --")
    test("opencode.py status", [python, "opencode.py", "status"])
    test("opencode.py run-once", [python, "opencode.py", "run-once"])
    test("opencode.py daemon status", [python, "opencode.py", "daemon", "status"])
    test("opencode.py daemon stop", [python, "opencode.py", "daemon", "stop"])

    # 4. heman.py subcommands
    print("\n-- heman.py Subcommands --")
    test("heman.py full cycle", [python, "heman.py"])
    test("heman.py --validate", [python, "heman.py", "--validate"])
    test("heman.py --evict", [python, "heman.py", "--evict"])
    test("heman.py --rebuild", [python, "heman.py", "--rebuild"])
    test("heman.py --connectivity", [python, "heman.py", "--connectivity"])

    # 5. Import check
    print("\n-- Import Check --")
    test("import opencode", [python, "-c", "import opencode; print('ok')"])
    test("import heman", [python, "-c", "import heman; print('ok')"])

    # Summary
    print("\n" + "=" * 60)
    print(f"  RESULTS: {PASS}/{TOTAL} passed, {FAIL}/{TOTAL} failed")
    print("=" * 60)

    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())