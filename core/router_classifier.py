#!/usr/bin/env python3
"""
HYDRA Router Classifier Interface (Phase 5.5)
=============================================
Defines abstract classifier backend interface allowing heuristic, semantic prototype,
local model, and remote LLM classifiers to be evaluated independently or in ensemble.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from core.task_features import task_feature_extractor, TaskFeatures
from core.semantic_matcher import semantic_matcher


class BaseRouterClassifier(ABC):
    """Abstract base for intent classification backends."""

    @abstractmethod
    def classify(self, prompt: str, features: TaskFeatures) -> Dict[str, float]:
        """Returns a domain-to-score distribution dictionary."""
        pass


class SemanticPrototypeClassifier(BaseRouterClassifier):
    """Zero-cost local semantic prototype centroid classifier."""

    def classify(self, prompt: str, features: TaskFeatures) -> Dict[str, float]:
        return semantic_matcher.compute_similarity_scores(prompt)


class StructuralFeatureClassifier(BaseRouterClassifier):
    """Structural task feature score classifier."""

    def classify(self, prompt: str, features: TaskFeatures) -> Dict[str, float]:
        return dict(features.feature_scores)


class EnsembleRouterClassifier(BaseRouterClassifier):
    """Fuses multi-modal evidence: structural features + semantic prototypes + heuristics."""

    def __init__(
        self,
        weight_semantic: float = 0.50,
        weight_structural: float = 0.35,
        weight_heuristic: float = 0.15,
    ):
        self.w_sem = weight_semantic
        self.w_struct = weight_structural
        self.w_heur = weight_heuristic
        self.sem_clf = SemanticPrototypeClassifier()
        self.struct_clf = StructuralFeatureClassifier()

    def classify(self, prompt: str, features: TaskFeatures) -> Dict[str, float]:
        sem_scores = self.sem_clf.classify(prompt, features)
        struct_scores = self.struct_clf.classify(prompt, features)

        domains = ["math", "code", "long_context", "local", "vision", "tool_use", "general"]
        fused: Dict[str, float] = {}

        for d in domains:
            s_val = sem_scores.get(d, 0.0)
            f_val = struct_scores.get(d, 0.0)
            fused[d] = (self.w_sem * s_val) + (self.w_struct * f_val)

        return fused


default_ensemble_classifier = EnsembleRouterClassifier()
