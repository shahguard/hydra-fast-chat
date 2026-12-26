"""The single local model (llama-server). Loopback only, so the engine cannot call a cloud model."""
import json, re, urllib.parse, urllib.request

class OfflineViolation(RuntimeError): ...

class LocalLLM:
    def __init__(self, base_url="http://127.0.0.1:8080", model_id="Qwen3-1.7B-Q4_K_M", ctx=4096, timeout=300):
        if urllib.parse.urlparse(base_url).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise OfflineViolation(f"LLM host is not loopback: {base_url}")
        self.base_url, self.model_id, self.ctx, self.timeout = base_url, model_id, ctx, timeout
        self.calls = self.truncated = self.parse_fail = 0
        self.log = []

    def available(self):
        try:
            urllib.request.urlopen(self.base_url + "/health", timeout=2); return True
        except Exception:
            return False

    def complete_json(self, user, schema, system="", temperature=0.0, seed=0, max_tokens=200, retries=1):
        for i in range(retries + 1):
            body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": user + " /no_think"}],
                    "temperature": temperature, "max_tokens": max_tokens, "seed": seed + i,
                    "response_format": {"type": "json_object", "schema": schema}}
            req = urllib.request.Request(self.base_url + "/v1/chat/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                d = json.load(r)
            self.calls += 1
            self.log.append({"model": self.model_id, "t": temperature, "seed": seed + i})
            if d["choices"][0].get("finish_reason") == "length": self.truncated += 1
            txt = re.sub(r"<think>.*?</think>", "", d["choices"][0]["message"]["content"], flags=re.S).strip()
            try:
                obj = json.loads(txt)
                if all(k in obj for k in schema.get("required", [])): return obj
            except Exception:
                pass
            self.parse_fail += 1
        return None
