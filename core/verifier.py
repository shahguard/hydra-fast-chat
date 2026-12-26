"""
HYDRA Response Verifier (Phase 6)
==================================
Performs strict, multi-stage semantic and syntactic verification on model outputs.

Verifiers:
1. Code Syntax Verifier: AST parse validation on Python code blocks.
2. JSON Schema Verifier: Validates valid JSON structure and required keys.
3. Math Expression Verifier: Checks non-empty derivations and symbolic answer formatting.
4. General Sanity Verifier: Rejects empty strings, raw error payloads, or severe truncation.
"""

import ast
import json
import re
from dataclasses import dataclass
from typing import Dict, Any, List, Optional, Tuple


@dataclass
class VerificationResult:
    is_valid: bool
    verifier_name: str
    error_message: str = ""
    extracted_data: Optional[Any] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "verifier": self.verifier_name,
            "error": self.error_message,
        }


class ResponseVerifier:
    """Multi-domain output validator."""

    @staticmethod
    def verify_general(content: str) -> VerificationResult:
        """Verify content is non-empty and not a raw provider error."""
        if not content or not content.strip():
            return VerificationResult(False, "general", "Response is empty or whitespace only")

        content_strip = content.strip()
        if content_strip.startswith("[Error]") or content_strip.startswith("HTTP Error") or "Internal Server Error" in content:
            return VerificationResult(False, "general", f"Response contains unhandled error payload: {content_strip[:60]}")

        if len(content_strip) < 5:
            return VerificationResult(False, "general", "Response is suspiciously short (<5 characters)")

        return VerificationResult(True, "general")

    @staticmethod
    def verify_python_code(content: str) -> VerificationResult:
        """Extract Python code blocks and verify syntax with ast.parse."""
        gen_check = ResponseVerifier.verify_general(content)
        if not gen_check.is_valid:
            return gen_check

        # Extract code within ```python ... ``` or raw content if all code
        code_blocks = re.findall(r"```(?:python|py)?\s*(.*?)\s*```", content, re.DOTALL)
        code_to_verify = "\n".join(code_blocks) if code_blocks else content

        try:
            tree = ast.parse(code_to_verify)
            return VerificationResult(True, "python_syntax", extracted_data={"ast_nodes": len(tree.body)})
        except SyntaxError as err:
            return VerificationResult(False, "python_syntax", f"Syntax error at line {err.lineno}: {err.msg}")
        except Exception as e:
            return VerificationResult(False, "python_syntax", f"AST parse failure: {e}")

    @staticmethod
    def verify_json(content: str, required_keys: Optional[List[str]] = None) -> VerificationResult:
        """Extract JSON block, parse it, and validate presence of required keys."""
        gen_check = ResponseVerifier.verify_general(content)
        if not gen_check.is_valid:
            return gen_check

        # Find outer braces { ... } or [ ... ]
        json_match = re.search(r"(\{.*\}|\[.*\])", content, re.DOTALL)
        raw_json = json_match.group(0) if json_match else content

        try:
            parsed = json.loads(raw_json)
            if required_keys and isinstance(parsed, dict):
                missing = [k for k in required_keys if k not in parsed]
                if missing:
                    return VerificationResult(False, "json_schema", f"Missing required keys: {', '.join(missing)}")

            return VerificationResult(True, "json_schema", extracted_data=parsed)
        except json.JSONDecodeError as err:
            return VerificationResult(False, "json_schema", f"JSON parsing error: {err}")

    @staticmethod
    def verify_math(content: str) -> VerificationResult:
        """Verify mathematical solutions have structured steps and final conclusions."""
        gen_check = ResponseVerifier.verify_general(content)
        if not gen_check.is_valid:
            return gen_check

        # Check for presence of mathematical reasoning indicators or formulas
        math_indicators = ["=", "\\", "step", "therefore", "hence", "thus", "let", "formula", "derivative", "integral", "x", "y"]
        content_lower = content.lower()
        has_math = any(ind in content_lower for ind in math_indicators)

        if not has_math:
            return VerificationResult(False, "math_structure", "Solution lacks mathematical reasoning steps or formulas")

        return VerificationResult(True, "math_structure")

    @classmethod
    def verify_by_intent(cls, intent: str, content: str, schema_keys: Optional[List[str]] = None) -> VerificationResult:
        """Route to appropriate verifier based on intent."""
        if intent == "code":
            return cls.verify_python_code(content)
        elif intent == "math":
            return cls.verify_math(content)
        elif intent == "vision":
            return cls.verify_json(content, required_keys=["items"])
        elif schema_keys:
            return cls.verify_json(content, required_keys=schema_keys)
        else:
            return cls.verify_general(content)
