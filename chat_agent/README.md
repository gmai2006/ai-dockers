# Chat Agent — self-hosted, bilingual (English / Spanish) chat + voice

One REST API (`chat-agent`, FastAPI) in front of local engines. Modeled on `../ai-cpu-stack`.
Nothing leaves the machine.

| Container | Image / code | Role |
|---|---|---|
| `chat-agent` | `./agent` (FastAPI) | Public API: sessions, system prompt, language detection, voice pipeline |
| `chat-ollama` | `ollama/ollama` | LLM. Default `qwen3:4b`; switch to `gemma3:4b` / `gemma3:12b` / `qwen3:8b` / `qwen3:32b` in `.env` |
| `chat-speaches` | `speaches` CPU, `Systran/faster-whisper-small` | Speech-to-text (multilingual, auto-detects es/en) |
| `chat-kokoro` | `kokoro-fastapi-cpu` (Kokoro-82M) | Text-to-speech; Spanish voice `ef_dora`, English `af_heart` |
| `chat-react-client` | `./react-client` | Test console (text, streaming, push-to-talk) |

## Run

```bash
./start_chat_agent.sh          # LLM on the NVIDIA GPU if nvidia-smi works, else CPU. --cpu forces CPU
./start_client.sh              # test console at http://localhost:3100
./stop_client.sh ; ./stop_chat_agent.sh
```
First start downloads the models (several GB) into the shared host folder `/srv/models` (`ollama/`, `huggingface/hub/`; see `../ai-cpu-stack/README.md`). GPU needs the NVIDIA Container Toolkit on the host.

API: `http://localhost:10100` (Swagger at `/docs`); other containers on `loveland-shared`: `http://chat-agent:8080`.

## Choosing the model (`LLM_MODEL` in `.env`)

| GPU memory | LLM_MODEL | Notes |
|---|---|---|
| 4 GB (GTX 1650, this dev machine) | `qwen3:4b` or `gemma3:4b` | ~2.5-3.5 GB at 4-bit; Whisper and Kokoro stay on CPU |
| 12 GB | `qwen3:8b` | |
| 16 GB | `gemma3:12b` | |
| 24 GB | `qwen3:32b` or `gemma3:27b` | Whisper/Kokoro on CPU or a second GPU |

Qwen3 and Gemma 3 both handle Spanish. Compare them on real resident questions. Reasoning ("thinking") is turned off for Qwen3 (`think:false`).

## Endpoints

| Method & URI | Purpose |
|---|---|
| `POST /v1/chat` | `{message, session_id?, context?, stream?}` → `{session_id, reply, lang}`; `stream:true` returns SSE (`data: {"delta": "..."}`, `[DONE]`) |
| `POST /v1/chat/voice` | multipart `file` (+ `session_id`, `language`, `context`) → `{transcript, reply, lang, audio_base64, audio_mime}` |
| `POST /v1/stt` | multipart `file` → `{text}` |
| `POST /v1/tts` | `{text, lang?}` → mp3 bytes |
| `POST /v1/chat/completions` | OpenAI-compatible pass-through to Ollama |
| `DELETE /v1/sessions/{id}` | forget a conversation |
| `GET /health` | status of LLM, STT, TTS |

`context` carries facts for one turn (retrieved city documents, the resident's open requests), the hook for retrieval and personalization. Set `CHAT_AGENT_API_KEY` to require header `X-API-Key`.

```bash
curl -s localhost:10100/v1/chat -H 'Content-Type: application/json' \
  -d '{"message":"¿Cómo reporto un bache en mi calle?"}'
```

## Customize
- Persona and rules: `agent/prompts/system.md` (mounted read-only; `docker compose restart chat-agent`).
- Sessions are in memory (1 hour TTL, 8 turns). Use Redis/Postgres before running several replicas.

## Limits to know
- Small models (4B) can be wrong or invent details; the prompt tells it not to, and `context` should supply facts. Test before exposing to residents.
- Voice on CPU: Whisper small + Kokoro add a few seconds per turn.
