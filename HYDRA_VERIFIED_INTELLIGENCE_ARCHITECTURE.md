# HYDRA V3.2 — Verified Intelligence Architecture

**Branch:** `v3.2-verified-intelligence` (V3.1 RC1 preserved untouched at `v3.1.0-rc1` / `e9ec2e1`)  
**Philosophy:** Correctness, reasoning quality, research quality, and independent verification take priority over token/latency optimization.

```text
                        [User Query / Task]
                                 │
          ┌──────────────────────┼──────────────────────┐
          ▼                      ▼                      ▼
  [Math Engine]          [Research Engine]       [LLM Providers]
  core/math_engine.py    core/research_engine.py  Qwen | DeepSeek
  (SymPy, Z3, NumPy,     (OpenAlex, arXiv,        (Inkling: Exp/
   AST Calc; Lean4=NA)    Local Technical Docs)    Unavailable)
          │                      │                      │
          └──────────────────────┼──────────────────────┘
                                 ▼
              [Independent Verification Engine]
              core/verification_engine.py
              • Claim Extraction & Assumption ID
              • Contradiction Detection
              • Deterministic / Symbolic / Source Checks
              • 5-Tier Claim Status + Abstention Gate
                                 │
                                 ▼
              [Verified Response + Provenance Report]
```

## Core Principle
* **Never mark an answer verified merely because two models agree.** Verification requires an independent deterministic, symbolic, SMT, or primary-source check, and every `VerificationReport` explicitly lists `checks_performed`.
