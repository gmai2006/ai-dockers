# Adding the chat agent to the resident application

Status key: `[ ]` todo · `[~]` in progress · `[x]` done. Update the box and the "Notes" column as you go.

## What resident already has (do not rebuild)
- **311 assistant**: Spring `AssistantResource` (`/v1/public/assistant/chat`, `/chat` JSON, `/handoff`, `/status`) → **Hayhooks** (Haystack agent, `docker/hayhooks`, compose profile `assistant`) → OpenAI model (`gpt-4o-mini`). The agent calls back four signed tools on `/v1/internal/assistant/*` (it can file requests). Mobile screen: `AssistantScreen.js`. Flag: `ASSISTANT_ENABLED`.
- **local-ai** (`application.yml`, `LOCAL_AI_*`): STT/TTS/summarize paths already point at an AI gateway (`ai-cpu-stack`); used by the phone channel.
- Shared Docker network `loveland-shared`; `resident-api` joins it.

## Approach
Two integrations, both over `loveland-shared`; the chat agent is **not** exposed to browsers/phones directly (resident-api stays the only public entry, so auth, rate limits and audit stay in one place).

- **A. Local brain for the existing 311 assistant (recommended first).** Point Hayhooks' OpenAI client at `http://chat-agent:8080/v1` so the same agent and tools run on Qwen3/Gemma. Replaces per-answer OpenAI cost and keeps resident data local.
- **B. Local voice and simple chat.** Point `local-ai.*` at the chat agent (`/v1/stt`, `/v1/tts` already match the paths) and add a voice endpoint in resident-api that proxies `/v1/chat/voice` for the app.

```
Mobile / web ──► resident-api ──► hayhooks (tools) ──► chat-agent /v1/chat/completions ──► ollama (Qwen3/Gemma 3)
                      │
                      └────────► chat-agent /v1/stt /v1/tts /v1/chat/voice ──► speaches, kokoro
```

## Steps

| # | Step | Status | Notes |
|---|---|---|---|
| 1 | Start the chat stack: `cd chat_agent && ./start_chat_agent.sh`, then `./start_client.sh` | [ ] | Wait for model pull; check `GET :10100/health` all "up" |
| 2 | Test in the console (http://localhost:3100): Spanish and English text, push-to-talk, "speak replies" | [ ] | Record latency (shown in console) |
| 3 | Pick the model: run 20 real resident questions (es + en) against `qwen3:4b` vs `gemma3:4b`; set `LLM_MODEL` | [ ] | Score accuracy, language match, tone |
| 4 | Tune `agent/prompts/system.md` with Loveland services and escalation rules (911, "talk to a person") | [ ] | |
| 5 | **A1** Join hayhooks to `loveland-shared`: in `resident/docker-compose.yml` set `networks: [assistant-net, shared-net]` | [ ] | assistant-net stays; it still must reach resident-api |
| 6 | **A2** Hayhooks env: `OPENAI_BASE_URL=http://chat-agent:8080/v1`, `OPENAI_API_KEY=local` (or the chat agent key), `ASSISTANT_LLM_MODEL=qwen3:4b` | [ ] | Check `docker/hayhooks/pipelines/civic-assistant/pipeline_wrapper.py` builds the OpenAI generator with a configurable base URL; add `api_base_url` if not |
| 7 | **A3** `docker compose --profile assistant up -d`, set `ASSISTANT_ENABLED=true`, `ASSISTANT_INTERNAL_SECRET`; ask the assistant a question and to file a request | [ ] | **Risk:** 4B models call tools unreliably. If tool calls fail use `gemma3:12b`/`qwen3:8b` (needs a bigger GPU) or keep OpenAI for tool-use and local for FAQ |
| 8 | **A4** Spanish check on the mobile `AssistantScreen` and web widget (replies in the resident's language) | [ ] | |
| 9 | **B1** Set `LOCAL_AI_ENABLED=true`, `LOCAL_AI_BASE_URL=http://chat-agent:8080`, `LOCAL_AI_TTS_VOICE=ef_dora` (or choose per language) | [ ] | Confirm `/v1/stt` response shape (`{text}`) matches what resident's client parses; `/v1/summarize` is not in the chat agent: keep `ai-gateway` for it or add it |
| 10 | **B2** Add `POST /v1/public/assistant/voice` in `AssistantResource`: multipart audio in, forwards to `chat-agent /v1/chat/voice` with the conversation id as `session_id`, returns transcript, reply, audio | [ ] | Same rate limits and consent text as the text chat |
| 11 | **B3** Mobile: add a "Talk" button to `AssistantScreen.js` (record with expo-av, post to the voice endpoint, play `audio_base64`); announce the reply for screen readers | [ ] | Keep text fallback; accessibility review (docs/accessibility) |
| 12 | Privacy and safety: no PII in prompts beyond need, log retention for transcripts, 911 notice, "AI-generated" disclosure, rate limits per user/IP | [ ] | Set `CHAT_AGENT_API_KEY` and send it from resident-api |
| 13 | Load test: concurrent chats on the target GPU; adjust `OLLAMA_NUM_PARALLEL`, model size | [ ] | 4 GB GPU is dev-only |
| 14 | Deploy: add chat stack to the production host (`loveland-shared` network), model volumes, GPU runtime, monitoring on `/health` | [ ] | Run behind resident's reverse proxy only |
| 15 | Retrieval (phase 2): feed `context` with city FAQ / legislative documents from loveland_cms and loveland_legislative | [ ] | Biggest accuracy gain for small models |

## Decisions to confirm
- Keep OpenAI for the filing/tool agent, or go fully local (step 7 risk)?
- Production GPU size (decides the model).
- Which Spanish voice (`ef_dora` female, `em_alex` male) and whether to translate to English for staff (LibreTranslate exists in resident).
