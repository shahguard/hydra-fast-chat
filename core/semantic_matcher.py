#!/usr/bin/env python3
"""
HYDRA Semantic Prototype Matcher (Phase 5.5)
============================================
Performs sovereign, in-memory TF-IDF and n-gram cosine similarity matching against
curated domain prototypes. Operates in sub-millisecond time with zero external API calls.
"""

import os
import re
import math
import pathlib
from typing import Dict, List, Tuple, Optional

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
PROTOTYPES_DIR = PROJECT_ROOT / "evaluation" / "routing_prototypes"


def _tokenize(text: str) -> List[str]:
    """Tokenize into words and subword character n-grams for robust morphology matching."""
    text_clean = text.lower()
    words = re.findall(r"[a-z0-9_\-\+\*\/\^]+", text_clean)
    tokens = list(words)
    # Add word bigrams
    for i in range(len(words) - 1):
        tokens.append(f"{words[i]}_{words[i+1]}")
    # Add char 3-grams for words >= 4 chars
    for w in words:
        if len(w) >= 4:
            for j in range(len(w) - 2):
                tokens.append(w[j : j + 3])
    return tokens


class SemanticPrototypeMatcher:
    """Computes cosine similarity against domain prototype centroids."""

    def __init__(self, prototypes_dir: Optional[pathlib.Path] = None):
        self.prototypes_dir = prototypes_dir or PROTOTYPES_DIR
        self.domain_prototypes: Dict[str, List[str]] = {}
        self.idf: Dict[str, float] = {}
        self.domain_centroids: Dict[str, Dict[str, float]] = {}
        self.vocab: set = set()
        self._load_and_fit()

    def _load_and_fit(self):
        if not self.prototypes_dir.exists():
            return

        all_docs = []
        doc_count = 0
        df: Dict[str, int] = {}

        for p_file in self.prototypes_dir.glob("*.txt"):
            domain = p_file.stem
            lines = [l.strip() for l in p_file.read_text(encoding="utf-8").splitlines() if l.strip()]
            self.domain_prototypes[domain] = lines

            for line in lines:
                tokens = set(_tokenize(line))
                doc_count += 1
                for t in tokens:
                    df[t] = df.get(t, 0) + 1
                    self.vocab.add(t)

        # Compute IDF
        for t, count in df.items():
            self.idf[t] = math.log((1.0 + doc_count) / (1.0 + count)) + 1.0

        # Compute domain centroid vectors
        for domain, lines in self.domain_prototypes.items():
            centroid: Dict[str, float] = {}
            for line in lines:
                vec = self._vectorize(line)
                for t, w in vec.items():
                    centroid[t] = centroid.get(t, 0.0) + w

            # Normalize centroid
            norm = math.sqrt(sum(v * v for v in centroid.values()))
            if norm > 0:
                self.domain_centroids[domain] = {t: v / norm for t, v in centroid.items()}
            else:
                self.domain_centroids[domain] = {}

    def _vectorize(self, text: str) -> Dict[str, float]:
        tokens = _tokenize(text)
        tf: Dict[str, float] = {}
        for t in tokens:
            tf[t] = tf.get(t, 0.0) + 1.0

        vec: Dict[str, float] = {}
        for t, count in tf.items():
            if t in self.idf:
                # Sublinear TF scaling
                vec[t] = (1.0 + math.log(count)) * self.idf[t]

        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm > 0:
            return {t: v / norm for t, v in vec.items()}
        return {}

    def compute_similarity_scores(self, prompt: str) -> Dict[str, float]:
        """Compute cosine similarity between the prompt and each domain prototype centroid."""
        q_vec = self._vectorize(prompt)
        if not q_vec or not self.domain_centroids:
            return {d: 0.0 for d in self.domain_prototypes.keys()}

        scores: Dict[str, float] = {}
        for domain, c_vec in self.domain_centroids.items():
            # Dot product of normalized vectors = cosine similarity
            dot = sum(w * c_vec.get(t, 0.0) for t, w in q_vec.items())
            scores[domain] = max(0.0, float(dot))

        # Softmax / min-max normalization
        max_s = max(scores.values()) if scores.values() else 0.0
        if max_s > 0:
            norm_scores = {d: round(s / max_s, 4) for d, s in scores.items()}
        else:
            norm_scores = {d: 0.0 for d in scores.keys()}

        return norm_scores


semantic_matcher = SemanticPrototypeMatcher()
