# PaddleOCR React Test Client

A small React (Vite) page, served by nginx in Docker, for testing the PaddleOCR API by hand.
Cloned from `ai-cpu-stack/react-client-ai-gateway` and adapted for PaddleOCR.

## What it does
- Upload an image, or click **Use sample invoice image** to generate one in the browser.
- Choose the OCR language and a minimum confidence.
- Shows the image with every detected text box drawn on it. Hovering a box (or a table row) highlights the matching line.
- Result tabs: **Text** (with a copy button), **Lines** (text and confidence, colour-coded), **Raw JSON**.
- The header badge shows whether the API is online, its device (cpu/gpu) and the languages loaded. Click it to re-check.

nginx forwards `/api/*` to `http://paddleocr:8000/*` over the Docker network, so the browser
needs no CORS setup.

## Usage
1. Start PaddleOCR first (it creates the Docker network `paddleocr-docker_default`):
   ```bash
   cd ..            # paddleocr-docker/
   ./start_docker.sh
   ```
2. Start the client:
   ```bash
   cd react-client-paddleocr
   ./start_client.sh
   ```
3. Open http://localhost:3001
4. Stop it:
   ```bash
   ./stop_client.sh
   ```

## Settings
| Variable            | Default                    | Description |
|---------------------|----------------------------|-------------|
| `CLIENT_PORT`       | `3001`                     | Host port of the test page |
| `PADDLEOCR_NETWORK` | `paddleocr-docker_default` | Docker network of the PaddleOCR container. Change it if you unzipped into a folder with another name: the network is `<folder>_default`. |

## Local development (without Docker)
```bash
cd react-client
npm install
npm run dev      # Vite proxies /api to http://localhost:11001
```
