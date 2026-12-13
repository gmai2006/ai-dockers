# Spark Dashboard — Ubuntu ARM64 Docker Deployment (Port 4000)

Real-time hardware (NVIDIA GPU, CPU, RAM) and LLM inference engine (`vLLM`, `SGLang`, `llama.cpp`, `Ollama`) monitoring dashboard for Ubuntu ARM64 (`aarch64`), configured on **port 4000** (avoiding Dockhand on port 3000) with host-network compatibility so `http://localhost:4000` is immediately reachable.

## Included Files
* `README.md` — Step-by-step setup and troubleshooting guide
* `Dockerfile` — Multi-stage ARM64-compatible image build
* `docker-compose.yml` — Service definition configured for port 4000 with NVIDIA GPU passthrough and host PID access
* `start_docker.sh` — Helper script to detect the host `docker` GID, start the stack on port 4000, and verify HTTP reachability
* `stop_docker.sh` — Helper script to cleanly stop and tear down the container

---

## Step-by-Step Instructions

### 1. Prerequisites
Ensure the following are installed on your Ubuntu ARM64 host:
1. **NVIDIA Drivers** (`nvidia-smi` returns valid GPU output)
2. **Docker Engine & Docker Compose plugin** (`docker compose version`)
3. **NVIDIA Container Toolkit** configured for Docker:
   ```bash
   sudo nvidia-ctk runtime configure --runtime=docker
   sudo systemctl restart docker
   ```

### 2. Extract and Set Permissions
Unzip the package and make the helper scripts executable:
```bash
unzip spark-dashboard-arm64-v3.zip -d spark-dashboard-arm64
cd spark-dashboard-arm64
chmod +x start_docker.sh stop_docker.sh
```

### 3. Configure Your LLM Inference Engine
Spark Dashboard auto-discovers running engines on their default ports (`8000` for vLLM, `30000` for SGLang, `9931`/`8080` for `llama.cpp`):
* **`llama.cpp` (`llama-server`):** Must be started with the `--metrics` flag so Prometheus telemetry is exposed:
  ```bash
  llama-server -m /path/to/model.gguf --host 0.0.0.0 --port 8080 --metrics
  ```
* **`vLLM`:** Exposes `/metrics` by default on port `8000`. If you run vLLM with `--api-key`, export `SPARK_DASHBOARD_PROVIDER_API_KEY=<your-key>` before running `./start_docker.sh`.

### 4. Start the Dashboard on Port 4000
Run the startup script:
```bash
./start_docker.sh
```
* To build the image locally from source using the included `Dockerfile`, run:
  ```bash
  ./start_docker.sh --build
  ```

### 5. Access the Web UI
Open your browser and navigate to:
```text
http://localhost:4000
```
Or from another machine on your network:
```text
http://<your-ubuntu-arm64-ip>:4000
```

### 6. Troubleshooting `localhost:4000` Not Accessible
If `http://localhost:4000` still does not load:
1. **Inspect container logs:**
   ```bash
   docker logs spark-dashboard
   ```
2. **Check what port the binary actually bound to inside the container:**
   ```bash
   docker exec spark-dashboard ss -tulpn || docker exec spark-dashboard netstat -tulpn
   ```
   *(If the prebuilt upstream image ignores `SPARK_DASHBOARD_PORT` and binds strictly to `3000`, set `INTERNAL_PORT=3000` in `.env` or run `INTERNAL_PORT=3000 ./start_docker.sh` so Docker maps host `4000 -> container 3000`.)*
3. **Verify UFW / firewall rules (for LAN access):**
   ```bash
   sudo ufw allow 4000/tcp
   ```

### 7. Stop the Dashboard
To stop the container (while preserving your custom dashboard layout in the `spark-dashboard-state` volume):
```bash
./stop_docker.sh
```
