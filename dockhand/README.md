# Dockhand Quick-Start Deployment

## Included Files
- `Dockerfile`: Defines the local Dockhand image build based on `fnsys/dockhand:latest`.
- `docker-compose.yml`: Configures port mapping (`3000:3000`), Docker socket access, and persistent volume storage (`dockhand_data`).
- `start_dockhand.sh`: Builds the image and starts the Dockhand container in detached mode.
- `stop_dockhand.sh`: Stops and removes the running Dockhand container while preserving persistent data.

## Usage
1. Unzip the archive and enter the directory:
   ```bash
   unzip dockhand_docker.zip -d dockhand_docker
   cd dockhand_docker
   ```
2. Make sure the scripts have execute permissions (if needed on your OS):
   ```bash
   chmod +x start_dockhand.sh stop_dockhand.sh
   ```
3. Build and start Dockhand:
   ```bash
   ./start_dockhand.sh
   ```
4. Open `http://localhost:3000` in your browser and immediately configure an admin account under **Settings > Authentication**.
5. To stop Dockhand:
   ```bash
   ./stop_dockhand.sh
   ```
