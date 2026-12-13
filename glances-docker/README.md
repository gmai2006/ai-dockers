# Glances Docker Setup

A containerized setup for **Glances**, a cross-platform real-time system monitoring tool, configured to run in Web UI mode with full host and Docker container visibility.

## Included Files

- **`Dockerfile`**: Builds a lightweight Python 3.11-based image with Glances (`[web,docker,gpu]` extras) and a built-in health check.
- **`docker-compose.yml`**: Configures the `glances-monitor` service with `pid: host`, `network_mode: host`, and read-only access to `/var/run/docker.sock` so Glances can monitor host hardware, network interfaces, and running containers.
- **`start_docker.sh`**: Builds (if necessary) and starts the Glances container in detached mode.
- **`stop_docker.sh`**: Stops and removes the running Glances container.
- **`README.md`**: Documentation on setup, usage, and configuration.

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) (with Docker Compose v2 or `docker-compose`)
- Linux host recommended for full `network_mode: host` and `pid: host` support

## How to Run

1. **Extract the archive** and navigate into the directory:
   ```bash
   unzip glances-docker.zip
   cd glances-docker
   ```

2. **Make the helper scripts executable** (if permissions were not preserved):
   ```bash
   chmod +x start_docker.sh stop_docker.sh
   ```

3. **Start Glances**:
   ```bash
   ./start_docker.sh
   ```

4. **Open the Web Interface**:
   Navigate to [http://localhost:61208](http://localhost:61208) in your browser.

5. **Stop Glances**:
   ```bash
   ./stop_docker.sh
   ```

## Customization

- **Change Port or CLI Flags**: Edit the `GLANCES_OPT` environment variable in `docker-compose.yml` (default: `-w -p 61208`).
- **Password Protection**: Change `GLANCES_OPT` to `-w --password` or mount a custom `glances.conf` file to `/root/.config/glances/glances.conf`.
- **macOS / Windows Note**: `network_mode: host` behaves differently on Docker Desktop for macOS/Windows. If `http://localhost:61208` is unreachable on Docker Desktop, remove `network_mode: host` from `docker-compose.yml` and add:
  ```yaml
  ports:
    - "61208:61208"
  ```
