# HYDRA Real CPU & System RAM Benchmark (`Qwen3-1.7B-Q4_K_M.gguf`)

**Host:** Intel(R) Core(TM) i5-6600 CPU @ 3.30GHz (4 cores / 4 threads), `8,069.9 MB` (~8 GB) DDR4 RAM, CPU-only (`-ngl 0`)  
**Measurement Method:** Windows `GlobalMemoryStatusEx` (total system RAM), `Get-Process` (`WorkingSet64`, `PeakWorkingSet64`, `CPU`), SSE streaming clock, and `llama-server` `timings` (`evaluation/live_local_validation.json`).

## 1. System & Process Memory
| Metric | Measured Value |
| :--- | :---: |
| **Total System RAM** | `8,069.9 MB` |
| **System RAM Before Model Load** | `5,219.4 MB` used (`2,850.5 MB` free, `64%` load) |
| **System RAM After Model Load** | `7,153.3 MB` used (`916.6 MB` free, `88%` load) |
| **`llama-server.exe` RSS After Load** | `2,004.68 MB` |
| **`llama-server.exe` Peak RSS** | `2,268.63 MB` |
| **HYDRA Python Process RSS** | `53.43 MB` |
| **`llama-server.exe` Cumulative CPU Time** | `276.72 s` |

## 2. Inference Speed & 2048-Context Performance
| Metric | Measured Value |
| :--- | :---: |
| **Model Load Time** | `2,874.0 ms` (`2.87 s`) |
| **Time to First Token (TTFT)** | `384.1 ms` (`58` SSE chunks in `6,324.3 ms`) |
| **Prompt Processing Speed** | `77.33 tok/s` |
| **Generation Speed** | `8.45 tok/s` (`11.08 tok/s` with thinking enabled) |
| **2048-Context Test (`1,313` tokens)** | `PASS` (`15,839.8 ms`, exact `"alpha"` recall) |
