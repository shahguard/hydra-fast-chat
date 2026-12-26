#!/usr/bin/env python3
"""
HYDRA V3.2 Dynamic Skill Registry (Phase 3 & Phase 4)
=====================================================
Discovers structured YAML skills under `hydra_skills/` without loading every
skill into every prompt. Activates only relevant skills based on the query/intent.
"""

import pathlib
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import yaml

SKILLS_ROOT = pathlib.Path(__file__).resolve().parent.parent / "hydra_skills"


@dataclass
class HydraSkill:
    name: str
    category: str
    description: str
    activation_conditions: List[str]
    required_inputs: List[str]
    instructions: str
    available_tools: List[str]
    safety_restrictions: List[str]
    expected_output: str
    verification_procedure: str
    test_cases: List[str] = field(default_factory=list)

    def to_prompt_block(self) -> str:
        return (
            f"[Skill: {self.name} ({self.category})]\n"
            f"Instructions: {self.instructions}\n"
            f"Verification: {self.verification_procedure}\n"
            f"Safety: {'; '.join(self.safety_restrictions)}"
        )


class SkillRegistry:
    def __init__(self, skills_dir: Optional[pathlib.Path] = None):
        self.skills_dir = pathlib.Path(skills_dir or SKILLS_ROOT)
        self.skills: Dict[str, HydraSkill] = {}
        self.discover()

    def discover(self):
        self.skills.clear()
        if not self.skills_dir.exists():
            return
        for fp in sorted(self.skills_dir.rglob("*.yaml")):
            data = yaml.safe_load(fp.read_text(encoding="utf-8")) or {}
            if not data.get("name"):
                continue
            cat = fp.parent.name
            self.skills[data["name"]] = HydraSkill(
                name=data["name"],
                category=cat,
                description=data.get("description", ""),
                activation_conditions=list(data.get("activation_conditions", [])),
                required_inputs=list(data.get("required_inputs", [])),
                instructions=data.get("instructions", ""),
                available_tools=list(data.get("available_tools", [])),
                safety_restrictions=list(data.get("safety_restrictions", [])),
                expected_output=data.get("expected_output", ""),
                verification_procedure=data.get("verification_procedure", ""),
                test_cases=list(data.get("test_cases", [])),
            )

    def activate_for_request(self, query: str, intent: str = "", max_skills: int = 2) -> List[HydraSkill]:
        """Select only the most relevant skills for the request (never load all skills)."""
        q_low = query.lower()
        scored: List[tuple] = []
        for skill in self.skills.values():
            score = 0
            for cond in skill.activation_conditions:
                if cond.lower() in q_low:
                    score += 2
            if intent and intent.lower() == skill.category.lower():
                score += 1
            if score > 0:
                scored.append((score, skill))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored[:max_skills]]


skill_registry = SkillRegistry()
