# HYDRA Platform Validation Report (Phase K)

**Date:** 2026-12-01  
**Host:** Windows PC (8 GB RAM, 1 TB storage, Python 3.14.6, Node.js v26.2.0, no Docker)

## 1. Separated Test Results

| Category | Suite / Command | Result | Notes |
| :--- | :--- | :---: | :--- |
| **Upstream / Baseline Regression** | `.\.venv\Scripts\python.exe run_all_tests.py` | **33 / 33 PASS** (`133.39s`) | Preserves all original foundation, security, adversarial, E2E, and independent suites. |
| **Router V2 Benchmark** | `.\.venv\Scripts\python.exe evaluation\compare_routers.py` | **80.0% / 93.8% / 74.0%** | Primary (210), Secondary (210), Ambiguous (100). ECE `0.1420`. |
| **Platform Integration (Phases B–I)** | `.\.venv\Scripts\python.exe tests\integration\test_platform_v3.py` | **7 / 7 PASS** | Verifies Providers, Router V3, Collaboration, Agent Gates, Memory Isolation, Real DOCX/Sandbox, and ASGI Auth/RBAC/API. |
| **Mocked Tests** | Collaboration test in `test_platform_v3.py` | **PASS (Mocked)** | Uses deterministic `invoke_override` to verify disagreement detection & 1-pass review without live API spend. |
| **Live Provider & External Runtimes** | `hydra.py doctor` | **10 PASS / 3 UNAVAILABLE** | `OPENROUTER_API_KEY` & Google Gemini configured; **Unavailable**: local Ollama (`localhost:11434`), `NVIDIA_API_KEY` (vision), PyTorch/CUDA (QLoRA), Docker (containerized LibreChat/OpenHands), `INKLING_API_BASE`. |

## 2. Missing Credentials / Optional External Services
- `INKLING_API_BASE` / `INKLING_API_KEY`: Required for live Inkling 2 Mini looped-transformer inference (see `notebooks/HYDRA_Colab_GPU_Lab.ipynb`).
- `NVIDIA_API_KEY`: Required for `extract.py` vision extraction.
- `QWEN_API_KEY` / `DEEPSEEK_API_KEY`: Optional native endpoints (OpenRouter is active as primary hosted fallback).
- `OPENHANDS_API_BASE` / `goose` CLI: Optional external agent runtimes (HYDRA native fallback active when absent).
