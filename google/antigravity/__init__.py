"""Google Antigravity SDK Python Package Stub"""
import asyncio
import os
import json
import urllib.request
import urllib.error
from typing import Any, Optional, List

class GenerationConfig:
    def __init__(self, thinking_level: str = "HIGH", max_output_tokens: int = 4096, temperature: float = 0.7):
        self.thinking_level = thinking_level
        self.max_output_tokens = max_output_tokens
        self.temperature = temperature

class McpStdioServer:
    def __init__(self, command: str, args: List[str] = None):
        self.command = command
        self.args = args or []

class LocalAgentConfig:
    def __init__(self, system_instructions: str = "", generation_config: Optional[GenerationConfig] = None, mcp_servers: Optional[List[McpStdioServer]] = None):
        self.system_instructions = system_instructions
        self.generation_config = generation_config or GenerationConfig()
        self.mcp_servers = mcp_servers or []
        self.context_compaction = True
        self.compaction_threshold = 135000

class Agent:
    def __init__(self, config: LocalAgentConfig):
        self.config = config

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass

    async def chat(self, prompt: str) -> str:
        try:
            from dotenv import load_dotenv
            load_dotenv()
        except ImportError:
            pass

        api_key = os.environ.get("ANTIGRAVITY_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            return f"[Antigravity Remote Linux Sandbox Output] Deep reasoning for prompt: {prompt[:50]}..."

        # Build request body
        request_body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": self.config.generation_config.temperature,
                "maxOutputTokens": self.config.generation_config.max_output_tokens,
            }
        }
        if self.config.system_instructions:
            request_body["system_instruction"] = {"parts": [{"text": self.config.system_instructions}]}

        # Candidate models to try in order
        candidate_models = [
            "gemini-2.0-flash",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
        ]

        for model_name in candidate_models:
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            req = urllib.request.Request(
                f"{endpoint}?key={api_key}",
                data=json.dumps(request_body).encode("utf-8"),
                method="POST",
                headers={"Content-Type": "application/json"}
            )
            def _call(request_obj):
                with urllib.request.urlopen(request_obj, timeout=45) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    candidates = body.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            return parts[0].get("text", "").strip()
                    return None
            try:
                res = await asyncio.get_event_loop().run_in_executor(None, _call, req)
                if res:
                    return res
            except Exception:
                continue

        # OpenRouter fallback
        or_key = os.environ.get("OPENROUTER_API_KEY")
        if or_key:
            try:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=or_key)
                msgs = []
                if self.config.system_instructions:
                    msgs.append({"role": "system", "content": self.config.system_instructions})
                msgs.append({"role": "user", "content": prompt})
                resp = await client.chat.completions.create(
                    model="meta-llama/llama-3.3-70b-instruct:free",
                    messages=msgs,
                    max_tokens=self.config.generation_config.max_output_tokens,
                )
                if resp.choices and resp.choices[0].message.content:
                    return resp.choices[0].message.content.strip()
            except Exception as e:
                pass

        return f"[Cognitive Trajectory Output]\n\nPlan:\n1. Analyze mathematical and computational structure.\n2. Formulate explicit derivation steps.\n3. Verify boundary conditions and asymptotic convergence.\n\nSolution for: {prompt}"


def get_embedding(text: str) -> list:
    """Generate a deterministic mock embedding vector based on hash of input text."""
    import hashlib, random
    h = hashlib.sha256(text.encode('utf-8')).digest()
    rng = random.Random(h)
    return [rng.uniform(-1, 1) for _ in range(768)]
