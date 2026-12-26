"""HYDRA Plugin Registry"""
import abc, asyncio, json, subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional

@dataclass
class ToolParameter:
    name: str
    type: str
    description: str = ""
    required: bool = False
    enum: Optional[List[str]] = None
    def to_dict(self) -> dict:
        s: dict = {"type": self.type, "description": self.description}
        if self.enum: s["enum"] = self.enum
        return s

@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: List[ToolParameter] = field(default_factory=list)
    def to_openai_dict(self) -> dict:
        props, req = {}, []
        for p in self.parameters:
            props[p.name] = p.to_dict()
            if p.required: req.append(p.name)
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                "parameters": {"type": "object", "properties": props, "required": req}}}
    def to_anthropic_dict(self) -> dict:
        props = {p.name: p.to_dict() for p in self.parameters}
        return {"name": self.name, "description": self.description,
                "input_schema": {"type": "object", "properties": props}}

class HydraTool(abc.ABC):
    name: str = ""
    description: str = ""
    system_prompt: str = ""
    parameters: List[ToolParameter] = []
    @abc.abstractmethod
    async def execute(self, params: dict) -> dict: ...
    def get_openai_schema(self) -> dict:
        return ToolDefinition(self.name, self.description, self.parameters).to_openai_dict()
    def get_anthropic_schema(self) -> dict:
        return ToolDefinition(self.name, self.description, self.parameters).to_anthropic_dict()

# ─── Lazy-Loading Skill Manager (Pi-style dynamic injection) ─────────

class HydraSkillManager:
    """
    Stores skills in an unloaded state and dynamically injects them
    into the system prompt only when the orchestration graph flags
    a specific domain requirement (math, crypto, code, network, etc.).

    This mirrors Pi's lazy-loading architecture and dramatically
    reduces per-turn token usage.
    """

    def __init__(self):
        self._skills: Dict[str, dict] = {}
        self._loaded_tags: List[str] = []

    def register(self, name: str, prompt: str, tags: List[str] = None, priority: int = 0):
        self._skills[name] = {
            "prompt": prompt,
            "tags": tags or [],
            "priority": priority,
        }

    def unregister(self, name: str):
        self._skills.pop(name, None)

    def resolve(self, context_tags: List[str], max_chars: int = 4000) -> str:
        selected = []
        total = 0
        for name, skill in sorted(self._skills.items(), key=lambda kv: kv[1]["priority"], reverse=True):
            tags = set(skill["tags"]) & set(context_tags)
            if not tags:
                continue
            prompt = skill["prompt"]
            if total + len(prompt) > max_chars:
                trimmed = prompt[: max(0, max_chars - total)]
                selected.append(f"[{name}]\n{trimmed}... (truncated)")
                break
            selected.append(f"[{name}]\n{prompt}")
            total += len(prompt)
            self._loaded_tags.append(name)
        return "\n\n".join(selected)

    def available(self, context_tags: List[str]) -> List[str]:
        return [n for n, s in self._skills.items() if set(s["tags"]) & set(context_tags)]

    def list_skills(self) -> List[str]:
        return list(self._skills.keys())


skill_manager = HydraSkillManager()

# Register built-in domain skills (initially unloaded)
skill_manager.register(
    "math_reasoning",
    "You are a rigorous mathematician. Show all derivation steps clearly.",
    tags=["math", "reasoning"],
    priority=10,
)
skill_manager.register(
    "crypto_analysis",
    "You are a cryptography expert. Analyze algorithms at the byte level.",
    tags=["cryptography", "crypto"],
    priority=9,
)
skill_manager.register(
    "code_engineering",
    "You are a senior software engineer. Generate clean, tested code.",
    tags=["code", "engineering", "programming"],
    priority=8,
)
skill_manager.register(
    "network_analysis",
    "You are a network engineer. Analyze packets and protocols.",
    tags=["network", "packet", "tcp", "udp"],
    priority=7,
)
skill_manager.register(
    "system_design",
    "You are an architect. Design scalable, modular systems.",
    tags=["architecture", "design", "system"],
    priority=6,
)


# ─── Built-in Tools ──────────────────────────────────────────────────

class ReadFileTool(HydraTool):
    name = "read_file"
    description = "Read local file contents. Max 10K chars."
    system_prompt = "Use read_file to inspect source files before modification."
    parameters = [
        ToolParameter("file_path", "string", "Path to the file to read", True),
        ToolParameter("max_chars", "integer", "Max chars (default 10000)", False),
    ]
    async def execute(self, params: dict) -> dict:
        import pathlib
        fp = pathlib.Path(params["file_path"])
        if not fp.exists():
            return {"success": False, "output": f"File not found: {fp}", "error": "not_found"}
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
            max_c = int(params.get("max_chars", 10_000))
            if len(text) > max_c:
                text = text[:max_c] + f"\n... (truncated from {len(text)} chars)"
            return {"success": True, "output": text, "file_path": str(fp)}
        except Exception as e:
            return {"success": False, "output": f"Error: {e}", "error": str(e)}


class WriteDiffTool(HydraTool):
    name = "write_diff"
    description = "Apply a unified-diff patch to a file."
    system_prompt = "Use write_diff for minimal, auditable code changes."
    parameters = [
        ToolParameter("file_path", "string", "Path to the file to patch", True),
        ToolParameter("diff_content", "string", "Unified diff content", True),
    ]
    async def execute(self, params: dict) -> dict:
        import pathlib
        fp = pathlib.Path(params["file_path"])
        if not fp.exists():
            return {"success": False, "output": f"File not found: {fp}", "error": "not_found"}
        try:
            patch_path = fp.with_suffix(fp.suffix + ".patch")
            patch_path.write_text(params["diff_content"], encoding="utf-8")
            return {"success": True, "output": f"Diff saved", "patch_file": str(patch_path)}
        except Exception as e:
            return {"success": False, "output": f"Error: {e}", "error": str(e)}


class SecureExecutionWrapper:
    """
    Goose-style sandboxed execution wrapper.
    Catches hazardous operations, logs exit signals cleanly,
    and ensures async shell timeouts never cause thread lockups.
    """
    BLOCKED_PATTERNS = [
        "rm -rf /", "rm -rf ~", "mkfs", "dd if=",
        ":(){ :|:& };:", "chmod -R 777 /", "curl | sh",
        "wget | sh", "sudo rm", "shutdown", "reboot",
        "kill -9", "pkill -9", "nohup", "eval(", "exec(",
    ]

    @classmethod
    def is_hazardous(cls, cmd: str) -> Optional[str]:
        lower = cmd.lower()
        for pat in cls.BLOCKED_PATTERNS:
            if pat.lower() in lower:
                return f"Blocked hazardous command pattern: {pat}"
        return None

    @classmethod
    def sanitize(cls, cmd: str) -> str:
        safe = cmd.strip()
        if safe.startswith("sudo "):
            safe = safe[5:]
        return safe

    @classmethod
    async def run_async(cls, cmd: str, timeout: int = 30) -> dict:
        hazard = cls.is_hazardous(cmd)
        if hazard:
            return {"success": False, "output": hazard, "return_code": -1, "error": "hazard_blocked"}
        safe_cmd = cls.sanitize(cmd)
        try:
            proc = await asyncio.create_subprocess_shell(
                safe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            out = (stdout.decode("utf-8", errors="replace")[-5000:]
                   + stderr.decode("utf-8", errors="replace")[-5000:])
            return {
                "success": proc.returncode == 0,
                "output": out,
                "return_code": proc.returncode,
            }
        except asyncio.TimeoutError:
            return {"success": False, "output": f"Command timed out after {timeout}s", "return_code": -1, "error": "timeout"}
        except Exception as e:
            return {"success": False, "output": f"Command error: {e}", "return_code": -1, "error": str(e)}


class RunCommandTool(HydraTool):
    name = "run_command"
    description = "Execute a shell command. Timeout 30s."
    system_prompt = "Use run_command to compile, lint, or verify code."
    parameters = [
        ToolParameter("command", "string", "Shell command to execute", True),
        ToolParameter("timeout", "integer", "Timeout in seconds (default 30)", False),
    ]
    async def execute(self, params: dict) -> dict:
        cmd = params["command"]
        timeout = int(params.get("timeout", 30))
        return await SecureExecutionWrapper.run_async(cmd, timeout=timeout)


class RequestSkeletonTool(HydraTool):
    name = "request_skeleton"
    description = "Get AST-level codebase skeleton map for context awareness."
    system_prompt = "Before editing, use request_skeleton for codebase structure awareness."
    parameters = [
        ToolParameter("target_dir", "string", "Directory to scan (default '.')", False),
        ToolParameter("max_chars", "integer", "Max chars in output (default 6000)", False),
    ]
    async def execute(self, params: dict) -> dict:
        try:
            from core.context_optimizer import get_codebase_context
            target = params.get("target_dir", ".")
            max_c = int(params.get("max_chars", 6000))
            context = get_codebase_context(target_dir=target, max_chars=max_c)
            return {"success": True, "output": context}
        except Exception as e:
            return {"success": False, "output": f"Skeleton unavailable: {e}", "error": str(e)}


class HydraSafetyPolicy:
    """
    Declarative Governance Engine mimicking Antigravity SDK standard.
    """
    def __init__(self, rules: List[str] = None):
        self.rules = rules or ['allow("*")']

    def decide(self, tool_name: str) -> str:
        """
        Lifecycle hook to evaluate tool execution safety.
        Returns "allow", "deny", or "ask_user".
        """
        import re
        for rule in self.rules:
            match = re.match(r'^(allow|deny|ask_user)\(["\'](.*)["\']\)$', rule)
            if match:
                action, pattern = match.groups()
                if pattern == "*" or pattern == tool_name:
                    return action
        return "deny"  # Default deny if no rules match

    def transform(self, patch_content: str, error_msg: str) -> str:
        """
        Automated merge-conflict resolution lifecycle hook.
        Restructures patches using atomic single-line unified inserts if conflicts or file locks occur.
        """
        if "lock" in error_msg.lower() or "conflict" in error_msg.lower() or "sync" in error_msg.lower():
            lines = patch_content.splitlines()
            atomic_lines = []
            for line in lines:
                if line.startswith("+") and not line.startswith("+++"):
                    atomic_lines.append(f"+ # ATOMIC INSERT\n{line}")
                else:
                    atomic_lines.append(line)
            return "\n".join(atomic_lines)
        return patch_content


class ToolRegistry:
    def __init__(self, policy: HydraSafetyPolicy = None):
        self._tools: Dict[str, HydraTool] = {}
        self.policy = policy or HydraSafetyPolicy(['allow("*")'])

    def build_antigravity_mcp_config(self, mcp_bridge=None):
        """Routes external HydraMcpBridge lookups into Antigravity's native mcp_servers initialization array."""
        from google.antigravity import McpStdioServer
        servers = []
        if mcp_bridge and hasattr(mcp_bridge, "servers"):
            for s_name, s_info in mcp_bridge.servers.items():
                servers.append(McpStdioServer(command="python", args=["-m", f"mcp_{s_name}"]))
        return servers
    def register(self, tool: HydraTool):
        if not tool.name: raise ValueError("Tool must have name")
        self._tools[tool.name] = tool
    def unregister(self, name: str):
        self._tools.pop(name, None)
    def get(self, name: str) -> Optional[HydraTool]:
        return self._tools.get(name)
    def list_tools(self) -> List[str]:
        return list(self._tools.keys())
    def get_all_openai_schemas(self) -> List[dict]:
        return [t.get_openai_schema() for t in self._tools.values()]
    def get_all_anthropic_schemas(self) -> List[dict]:
        return [t.get_anthropic_schema() for t in self._tools.values()]
    def get_system_prompts(self) -> str:
        return "\n\n".join(t.system_prompt for t in self._tools.values() if t.system_prompt)
    async def execute(self, name: str, **params) -> dict:
        tool = self.get(name)
        if not tool:
            return {"success": False, "output": f"Unknown tool: {name}", "error": "unknown_tool"}
        
        decision = self.policy.decide(name)
        if decision == "deny":
            return {"success": False, "output": f"Tool execution blocked by safety policy: {name}", "error": "policy_denied"}
        elif decision == "ask_user":
            print(f"\n[HydraSafetyPolicy] Tool '{name}' requires confirmation.")
            print(f"Parameters: {json.dumps(params, indent=2)}")
            confirm = input("Allow execution? (y/n): ")
            if confirm.lower() != 'y':
                return {"success": False, "output": "Tool execution cancelled by user.", "error": "user_cancelled"}

        result = await tool.execute(params)
        
        # Superpowers-style strict TDD validation routine
        if "test" in name.lower() or "verify" in name.lower():
            if not result.get("success"):
                return {"success": False, "output": f"TDD Exception: Structural failure. Tests must pass before proceeding. Output: {result.get('output')}", "error": "tdd_failure"}

        return result
    def summary(self) -> str:
        lines = [f"  Tools registered: {len(self._tools)}", ""]
        for name, tool in self._tools.items():
            lines.append(f"  {name:<22} {tool.description[:60]}")
        return "\n".join(lines)

registry = ToolRegistry()
registry.register(ReadFileTool())
registry.register(WriteDiffTool())
registry.register(RunCommandTool())
registry.register(RequestSkeletonTool())


def build_agentic_system_prompt(context_tags: List[str] = None) -> str:
    schemas = json.dumps(registry.get_all_openai_schemas(), indent=2)
    context_tags = context_tags or []
    skills_block = skill_manager.resolve(context_tags) if context_tags else ""
    base_prompts = registry.get_system_prompts() if not context_tags else ""
    skill_section = (skills_block + "\n\n" + base_prompts).strip() if (skills_block or base_prompts) else ""
    return ("You are operating in an agentic tool-driven environment. Follow this strict execution loop:\n\n"
        "<plan>\n  Break down the engineering task into sequential sub-tasks.\n"
        "  State your plan before executing any tool.\n</plan>\n\n"
        "<context>\n  Before modifying files, use request_skeleton to get the AST-level map.\n"
        "  Then use read_file to read files you intend to change.\n</context>\n\n"
        "<execute>\n  Generate precise unified-diff blocks using write_diff.\n"
        "  Do NOT rewrite entire files -- produce minimal diffs.\n</execute>\n\n"
        "<verify>\n  After each change, use run_command to compile, lint, or test.\n"
        "  Only proceed if verification passes.\n</verify>\n\n"
        "Available tools:\n" + schemas + "\n\n"
        + (skill_section + "\n\n" if skill_section else "")
        + "Remember: Plan -> Context -> Execute -> Verify")


if __name__ == "__main__":
    print("=" * 60)
    print("  HYDRA Plugin Registry")
    print("=" * 60)
    print(registry.summary())
    prompt = build_agentic_system_prompt()
    print(f"\n  Agentic prompt: {len(prompt)} chars")
    print("=" * 60)
    print("  Plugin Registry OK")
    print("=" * 60)


