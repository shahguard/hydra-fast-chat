"""HYDRA APEX GRPO / LoRA Training Interface (Section 7.2).

Channel 3 (Model Improvement) preparation interface.
NOT invoked by default in APEX v1.0.

Honest runtime limitation:
  The local CPU inference server (`bin/llama-server.exe` running Qwen3-1.7B-Q4_K_M)
  exposes OpenAI-compatible inference endpoints only and does NOT expose
  token-level trainable weight gradients, reference-policy KL updates, or
  backpropagation. Actual GRPO/LoRA weight training requires a separate offline
  PyTorch/PEFT/TRL training environment.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional

from memory.apex_db import ApexDatabase


@dataclass
class TrainingConfig:
    model_id: str
    training_method: str  # SFT | LoRA | QLoRA | GRPO
    kl_beta: float = 0.04
    learning_rate: float = 1e-5
    allow_weight_updates: bool = False


class GRPOTrainerInterface:
    """Documented interface for future policy-gradient / LoRA checkpointing."""

    def __init__(self, db: Optional[ApexDatabase] = None) -> None:
        self.db = db or ApexDatabase()

    def is_training_supported_by_runtime(self) -> tuple[bool, str]:
        return (
            False,
            "Current local runtime (llama-server.exe CPU GGUF inference) does not expose "
            "trainable weight gradients or token-level log-prob policy updates.",
        )

    def register_checkpoint(
        self,
        *,
        model_id: str,
        checkpoint_path: str,
        training_method: str,
        evaluation: Dict[str, Any],
        parent_checkpoint_id: Optional[str] = None,
        status: str = "EVALUATED",
    ) -> str:
        ckpt_id = f"CKPT-{uuid.uuid4().hex[:10].upper()}"
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO model_checkpoints(
                    id, model_id, parent_checkpoint_id, checkpoint_path, training_method, evaluation_json, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ckpt_id, model_id, parent_checkpoint_id, checkpoint_path, training_method, json.dumps(evaluation), status, time.time()),
            )
        return ckpt_id
