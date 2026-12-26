# HYDRA Offline CPU & Memory Benchmark

**Script:** `evaluation/offline_cpu_benchmark.py` (`evaluation/offline_cpu_benchmark.json`)  
**Host CPU:** Intel(R) Core(TM) i5-6600 CPU @ 3.30GHz (4 cores, 4 threads)  
**Timestamp (UTC):** `2026-12-02T06:22:03Z`

## 1. Measured HYDRA Offline Runtime Overhead
| Subsystem | Measured Result |
| :--- | :---: |
| **Python Traced Peak Memory** | `38.88 MB` |
| **Semantic Code Index (`116` files / `689` symbols)** | `3427.36 ms` |
| **SymPy + Z3 Formal/Symbolic Math** | `3354.59 ms` |
| **Independent Verification Engine** | `12.12 ms` |
| **Total Startup & Bench Time** | `6974.01 ms` |

## 2. Local `llama.cpp` (`Qwen3-1.7B-Instruct-Q4_K_M`) Metrics
| Metric | Measured Result |
| :--- | :---: |
| **Model Load Time** | `NOT_MEASURED` (`llama-server` & `models/Qwen3-1.7B-Q4_K_M.gguf` not present on host) |
| **Tokens Per Second (CPU)** | `NOT_MEASURED` |
| **First-Token Latency** | `NOT_MEASURED` |

*No performance targets or tok/s numbers were fabricated.* Once `llama-server.exe` and `Qwen3-1.7B-Q4_K_M.gguf` are placed on disk, re-run `evaluation/offline_cpu_benchmark.py` to record live CPU tok/s.
