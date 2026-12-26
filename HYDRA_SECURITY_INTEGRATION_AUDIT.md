# HYDRA Security Integration Audit

* **Inspect-Before-Install**: Zero external `install.sh` scripts (`fable5-mode/install.sh`) were executed. All methodology adaptations were implemented natively in Python.
* **Browser Isolation**: `PlaywrightMcpBridge` enforces `--isolated`, blocks `file://`, sanitizes untrusted web text, and requires `approved_by_human=True` for consequential actions.
* **Code Sandbox**: `execute_python_sandboxed` (`read_only=True`) blocks `subprocess`, `shutil`, `socket`, `urllib`, `requests`, `httpx`, `open(`, `eval(`, `exec(`.
* **All Independent Security Tests**: `test_v31_security_validation.py` (`11 PASS`, `1 NOT_EXECUTED` Windows symlink privilege) + `test_v32_oss_capabilities.py` (`PASS`).
