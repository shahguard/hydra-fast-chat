# HYDRA Browser Automation Specification (`core/integrations/playwright_bridge.py`)

* **Runtime**: Optional external `@playwright/mcp@latest --isolated` (`Apache-2.0`) via `McpStdioClient`.
* **Security Guards**:
  1. `validate_action()` blocks `file://` URLs (prohibits local machine filesystem access) and blocks consequential actions (`purchase`, `checkout`, `pay`, `transfer`, `delete`, `billing`, `subscribe`) unless `approved_by_human=True`.
  2. `sanitize_untrusted_web_text()` redacts prompt-injection directives and `Bearer` tokens from scraped DOM output.
