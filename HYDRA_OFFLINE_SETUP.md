# HYDRA Offline-First Setup Guide (Intel i5 6th Gen / 8 GB RAM / CPU-Only)

## 1. Hardware & Target Stack
* **CPU**: Intel Core i5-6600 (6th Gen, 4 cores / 4 threads, 3.30 GHz)
* **RAM**: 8 GB DDR4 (CPU-only inference)
* **Local Engine**: `llama.cpp` (`llama-server.exe` or `llama-cpp-python`)
* **Target Model**: `Qwen3-1.7B-Instruct-Q4_K_M.gguf` (`~1.1–1.3 GB` RAM footprint, `2048`-token context)

## 2. Manual Model & Runtime Placement (No Auto-Downloads)
HYDRA **never** auto-downloads weights in `OFFLINE_ONLY` mode. Before disconnecting the internet:
1. Download the Windows x64 CPU release of `llama.cpp` (`llama-server.exe`) and place it in `bin/llama-server.exe` (or on `PATH`).
2. Download `Qwen3-1.7B-Instruct-Q4_K_M.gguf` and place it at `models/Qwen3-1.7B-Q4_K_M.gguf` (or set `LLAMACPP_MODEL_PATH`).
3. Start the local inference server (single loaded model, 2048 ctx, 4 CPU threads):
   ```powershell
   bin\llama-server.exe -m models\Qwen3-1.7B-Q4_K_M.gguf -c 2048 -t 4 -ngl 0 --reasoning off --host 127.0.0.1 --port 8080
   ```

## 3. Enable Strict `OFFLINE_ONLY` Mode
Set `OFFLINE_ONLY=true` in `.env` (or create an empty `OFFLINE_ONLY` file in the repository root), then start HYDRA:
```powershell
$env:OFFLINE_ONLY="true"
.\.venv\Scripts\uvicorn.exe platform_api.server:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/` and select **Qwen3-1.7B GGUF (Local CPU)** or **HYDRA Auto-Router**.
