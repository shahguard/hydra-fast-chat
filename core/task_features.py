#!/usr/bin/env python3
"""
HYDRA Task Feature Extraction Engine (Phase 5.5)
================================================
Performs deep structural, lexical, and contextual feature extraction from raw user requests.
Supplies multi-dimensional task signals to the hybrid semantic router.
"""

import re
from typing import Dict, Any, List, Optional


class TaskFeatures:
    """Encapsulates structured task indicators extracted from a prompt."""

    def __init__(
        self,
        has_code_request: bool = False,
        has_math_operation: bool = False,
        has_file_reference: bool = False,
        has_image_reference: bool = False,
        requires_external_action: bool = False,
        requires_local_execution: bool = False,
        is_privacy_sensitive: bool = False,
        estimated_context_size: str = "low",  # low, medium, high, massive
        requires_structured_output: bool = False,
        has_multitask_intent: bool = False,
        feature_scores: Optional[Dict[str, float]] = None,
        detected_extensions: Optional[List[str]] = None,
        detected_constraints: Optional[List[str]] = None,
    ):
        self.has_code_request = has_code_request
        self.has_math_operation = has_math_operation
        self.has_file_reference = has_file_reference
        self.has_image_reference = has_image_reference
        self.requires_external_action = requires_external_action
        self.requires_local_execution = requires_local_execution
        self.is_privacy_sensitive = is_privacy_sensitive
        self.estimated_context_size = estimated_context_size
        self.requires_structured_output = requires_structured_output
        self.has_multitask_intent = has_multitask_intent
        self.feature_scores = feature_scores or {}
        self.detected_extensions = detected_extensions or []
        self.detected_constraints = detected_constraints or []

    def to_dict(self) -> Dict[str, Any]:
        return {
            "has_code_request": self.has_code_request,
            "has_math_operation": self.has_math_operation,
            "has_file_reference": self.has_file_reference,
            "has_image_reference": self.has_image_reference,
            "requires_external_action": self.requires_external_action,
            "requires_local_execution": self.requires_local_execution,
            "is_privacy_sensitive": self.is_privacy_sensitive,
            "estimated_context_size": self.estimated_context_size,
            "requires_structured_output": self.requires_structured_output,
            "has_multitask_intent": self.has_multitask_intent,
            "feature_scores": self.feature_scores,
            "detected_extensions": self.detected_extensions,
            "detected_constraints": self.detected_constraints,
        }


class TaskFeatureExtractor:
    """Extracts structural task features using high-speed lexical and syntactic analyzers."""

    def __init__(self):
        # 1. Code indicators
        self._code_verbs = re.compile(
            r"\b(write|implement|refactor|debug|fix|create|compile|optimize|build|develop|program)\b", re.IGNORECASE
        )
        self._code_nouns = re.compile(
            r"\b(function|class|method|module|script|api|algorithm|decorator|reducer|middleware|regex|ast|macro|schema|closure|struct|macro|component|endpoint|service|worker|microservice|trie|b-tree|queue|stack|lock-free|mutex|semaphore|binary search|lru cache|websocket)\b",
            re.IGNORECASE,
        )
        self._code_langs = re.compile(
            r"\b(python|javascript|typescript|c\+\+|rust|golang|go|java|c#|sql|html|css|yaml|json|toml|dockerfile|prisma|django|fastapi|react|vue|node\.js|graphql|bash|shell)\b",
            re.IGNORECASE,
        )

        # 2. Math indicators
        self._math_verbs = re.compile(
            r"\b(calculate|compute|solve|derive|evaluate|convert|integrate|differentiate|multiply|divide|estimate|sum|deduce|interpolate|prove|find all real solutions)\b",
            re.IGNORECASE,
        )
        self._math_nouns = re.compile(
            r"\b(integral|derivative|matrix|eigen|determinant|polynomial|equation|equations|formula|proof|theorem|how much|how many|total distance|total cost|per day|mph|speed|variance|standard deviation|probability|deflection|shear|stress|strain|moment|force|pressure|area|volume|perimeter|centroid|angle|radius|diameter|modulus|aspect ratio|percentage|ratio|psf|kpa|kn|mm|sqm|sqft|kg|u-value|stc|fourier|radians|degrees)\b",
            re.IGNORECASE,
        )
        self._math_symbols = re.compile(r"[\d\.\s\+\-\*\/\(\)\^\=><×÷]{4,}")

        # 3. Vision indicators
        self._vision_nouns = re.compile(
            r"\b(drawing|blueprint|elevation|floor plan|diagram|schematic|cad|pdf|photo|image|picture|scan|snapshot|layout|cross-section|detail|facade|transom|mullion|spandrel|glass panel|curtain wall|storefront|thermal imaging|satellite|heatmap|inspection photo|annotation|handwritten)\b",
            re.IGNORECASE,
        )
        self._vision_verbs = re.compile(
            r"\b(read|extract|detect|inspect|examine|scan|identify|recognize|measure|trace|locate)\b", re.IGNORECASE
        )

        # 4. Long Context & Volume indicators
        self._multi_doc_terms = re.compile(
            r"\b(all|entire|across|every|multiple|batch|collection|history|corpus|complete|full|hundreds|thousands|\d+\s*(files|documents|reports|pages|transcripts|minutes|records|modules|repos|reviews|post-mortems|postmortems|tickets|clauses|patents|rfps))\b",
            re.IGNORECASE,
        )
        self._synthesis_verbs = re.compile(
            r"\b(synthesize|cross-reference|audit|trace|aggregate|consolidate|unify|map out|compare all|survey|comprehensive review|end-to-end)\b",
            re.IGNORECASE,
        )

        # 5. Local & Privacy indicators
        self._local_terms = re.compile(
            r"\b(local|locally|offline|on-device|on-premise|self-hosted|air-gapped|sovereign|private server|internal|confidential|classified|secret|proprietary|non-disclosure|nda|hipaa|gdpr|no cloud|without sending|without third-party|without external|do not send|intranet|secure enclave)\b",
            re.IGNORECASE,
        )

        # 6. Tool Use indicators
        self._tool_verbs = re.compile(
            r"\b(search|find|list|create directory|make directory|mkdir|delete|remove|rm|move|rename|copy|cp|execute|run command|terminate|kill process|inspect disk|check disk|git status|git diff|git log|grep|ripgrep|workspace|filesystem|mcp|call the \w+ tool|use the \w+ (tool|api)|execute the \w+ tool|search the \w+ (database|archive|catalog|repository|filesystem))\b",
            re.IGNORECASE,
        )
        self._file_extensions = re.compile(
            r"\.([a-zA-Z0-9_-]+)\b|\b([a-zA-Z0-9_\-\/]+\.(py|ts|js|json|csv|yaml|yml|md|txt|sql|html|css|rs|go|cpp|c|java|xml|log|pdf|cad|dwg|dxf|png|jpg))\b",
            re.IGNORECASE,
        )

    def extract(self, prompt: str) -> TaskFeatures:
        p = prompt.strip()

        # Extract file references & extensions
        ext_matches = [m.group(0).lower() for m in self._file_extensions.finditer(p)]
        has_file_ref = len(ext_matches) > 0 or bool(re.search(r"\b(file|folder|directory|path|repo|workspace|disk)\b", p, re.IGNORECASE))

        # Code features
        has_code_v = bool(self._code_verbs.search(p))
        has_code_n = bool(self._code_nouns.search(p))
        has_code_l = bool(self._code_langs.search(p))
        code_score = (1.5 if has_code_v else 0.0) + (1.2 if has_code_n else 0.0) + (1.0 if has_code_l else 0.0)
        has_code = (code_score >= 1.5) or (has_code_l and (has_code_v or has_code_n))

        # Math features
        has_math_v = bool(self._math_verbs.search(p))
        has_math_n = bool(self._math_nouns.search(p))
        has_math_s = bool(self._math_symbols.search(p))
        math_score = (1.5 if has_math_v else 0.0) + (1.2 if has_math_n else 0.0) + (1.0 if has_math_s else 0.0)
        has_math = (math_score >= 1.5) or (has_math_v and (has_math_n or has_math_s))

        # Vision features
        has_vis_n = bool(self._vision_nouns.search(p))
        has_vis_v = bool(self._vision_verbs.search(p))
        has_vision = has_vis_n and (has_vis_v or ("drawing" in p.lower() or "blueprint" in p.lower() or "elevation" in p.lower() or "image" in p.lower()))

        # Long Context features
        multi_doc = bool(self._multi_doc_terms.search(p))
        synth_v = bool(self._synthesis_verbs.search(p))
        has_scale_cue = bool(re.search(r"\b(\d{2,}|\d+\s*000|hundreds|thousands|entire|complete|all)\s*(files|pages|documents|lines|transcripts|records|modules|repos|commits)\b", p, re.IGNORECASE))
        
        ctx_size = "low"
        if has_scale_cue or (multi_doc and synth_v):
            ctx_size = "massive" if "10,000" in p or "1,000" in p or "500" in p or "200-page" in p or "entire repo" in p.lower() else "high"
        elif multi_doc or synth_v:
            ctx_size = "medium"

        # Local & Privacy features
        is_local = bool(self._local_terms.search(p))
        is_privacy = bool(re.search(r"\b(confidential|patient|medical|hipaa|classified|secret|proprietary|gdpr|defense|whistleblower|financial audit)\b", p, re.IGNORECASE))

        # Tool Use / System Action features
        has_tool_v = bool(self._tool_verbs.search(p))
        is_imperative_action = bool(re.match(r"^(search|find all|list|create|make directory|mkdir|delete|remove|move|rename|copy|execute|run|inspect|query|check if|read the (first|last|\d+)|terminate|kill)\b", p, re.IGNORECASE))
        requires_ext_action = (has_tool_v and has_file_ref) or is_imperative_action or bool(re.search(r"\b(workspace|repository|git status|git diff|git log|pytest|flake8|mcp|disk space|running processes|subprocesses|subprocess)\b", p, re.IGNORECASE))

        # Multi-task composite check
        active_domains = sum([1 for flag in [has_code, has_math, has_vision, ctx_size in ("high", "massive"), requires_ext_action] if flag])
        is_multitask = active_domains >= 2

        constraints = []
        if is_local:
            constraints.append("local_only")
        if is_privacy:
            constraints.append("privacy_sensitive")
        if "read only" in p.lower() or "without modifying" in p.lower():
            constraints.append("read_only")

        scores = {
            "code": min(code_score / 3.0, 1.0),
            "math": min(math_score / 3.0, 1.0),
            "vision": 0.85 if has_vision else (0.4 if has_vis_n else 0.0),
            "long_context": 0.9 if ctx_size in ("high", "massive") else (0.5 if ctx_size == "medium" else 0.0),
            "tool_use": 0.85 if requires_ext_action else (0.4 if has_file_ref else 0.0),
            "local": 0.95 if is_local else 0.0,
        }

        return TaskFeatures(
            has_code_request=has_code,
            has_math_operation=has_math,
            has_file_reference=has_file_ref,
            has_image_reference=has_vis_n,
            requires_external_action=requires_ext_action,
            requires_local_execution=is_local,
            is_privacy_sensitive=is_privacy,
            estimated_context_size=ctx_size,
            requires_structured_output=bool(re.search(r"\b(matrix|table|json|csv|xml|schema|list of)\b", p, re.IGNORECASE)),
            has_multitask_intent=is_multitask,
            feature_scores=scores,
            detected_extensions=ext_matches,
            detected_constraints=constraints,
        )


task_feature_extractor = TaskFeatureExtractor()
