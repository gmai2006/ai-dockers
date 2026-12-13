# Local Entra ID Emulator (React + Spring Boot)

Complete local development stack wiring **Entra Local** (`ghcr.io/cmaneu/entra-local`) with a **React** MSAL SPA, a **Spring Boot** OAuth2 Resource Server (with JWT audience & role/group mapping), and MockMvc integration tests.

## Quick Start

1. Make the seed script executable (optional on Linux/macOS, mounted read-only in Docker Compose):
   ```bash
   chmod +x seed.sh
   ```
2. Start the stack:
   ```bash
   docker compose up --build
   ```
3. Open `https://localhost:8443` once in your browser and accept the self-signed TLS certificate warning.
4. Open `http://localhost:5173`, click **Sign in with Entra Local**, and log in with:
   - **Username:** `ada@contoso.local`
   - **Password:** `DevPassword123!`

## Running Spring Boot Integration Tests

Inside the `backend/` directory:
```bash
mvn test
```
