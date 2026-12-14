# Top open-weight models by category, December 2026

Snapshot date: **2026-12-13**.

**Sources:** Hugging Face trending lists for each pipeline tag, the HF Open ASR Leaderboard dataset,
the Artificial Analysis open-source table (AA Intelligence Index), arena.ai, and the model cards named below.

**How to read this:**
- The HF "trending" sort ranks by popularity, not quality. Within each category the order below uses benchmark data
  where we had it (AA index, ASR WER), and HF trending position plus card claims where we didn't.
- Benchmark figures marked *(self-reported)* come from the vendor's own model card.
- **Memory:** a figure marked **card** is stated on the model card. Every other figure is an **estimate for the weights
  only**, at about 2 GB per billion params in BF16, about 1 GB in FP8, and about 0.6 GB in 4-bit (Q4/NF4/GGUF).
  Add 10–30% for KV cache and activations. Long contexts and video need more.
  **MoE models must hold all their parameters in memory.** The active-parameter count sets the speed, not the memory.
- `n/s` means the page did not state it. Check the license before any commercial use; several of these models are
  non-commercial or use a custom license.

---

## 1. Coding

| # | Model (HF repo) | Params (total / active) | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `moonshotai/Kimi-K3.1-Pro` | 2.8T / 104B MoE | Frontier general and coding model, 1M context | Highest AA index of any open model (47). Card cites large gains in coding and 3D creation | ~1.5 TB (MXFP4 weights). Needs a multi-node GPU cluster | Kimi K3.1 Pro License (custom) |
| 2 | `zai-org/GLM-5.3` | 753B MoE | Coding and agentic model | Card: "most capable open-weights model for coding" *(self-reported)* | ~450 GB Q4 / ~750 GB FP8 (8×H200 class) | GLM-5.3 (custom) |
| 3 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 552B / 16B (AA). The HF listing shows 763B | Coding, agents, reasoning, image input, 1M context | AA index 32. Low active params, so it runs fast for its size | ~330–460 GB Q4 / ~550–760 GB FP8 | n/s |
| 4 | `Qwen/Qwen3-Coder-Next` | 80B / 3B MoE | Coding agent with tool calling. Non-thinking mode only. 262k context | Purpose-built for agentic coding (Feb 2026). Fast, with 3B active | ~48 GB Q4 / ~80 GB FP8 / ~160 GB BF16 | Apache-2.0 |
| 5 | `Qwen/Qwen4-35B-A3B` | 35B / 3B (57B on disk with n-gram embeddings and MTP) | Agentic coding, frontend, 3D and game dev; vision input; 1M context | Newest Qwen (Dec 2026). The most-forked base on HF right now. AA index 25 | ~35 GB Q4 / ~115 GB BF16. Fits one 48 GB GPU at Q4 | Apache-2.0 |
| 6 | `Qwen/Qwen3-Coder-30B-A3B-Instruct` | 30B / 3B MoE | Coder instruct model | Popular local coding model. Runs fast on a single GPU | ~18 GB Q4 / ~61 GB BF16 | Apache-2.0 |
| 7 | `thinkingmachines/Inkling-2-Mini` | 26.4B / 3.4B looped MoE | Multimodal general model, 1M context. Has a 3D-coding community fine-tune | Strong for its size. Ships in NVFP4/MXFP8 | **card:** ~20 GB checkpoint, 32 GB+ VRAM recommended | Apache-2.0 |
| 8 | `Qwen/Qwen2.5-Coder-32B-Instruct` | 32B dense | Coder instruct model (Jan 2025) | Mature, with wide tooling support. Still in the HF code top list | ~20 GB Q4 / ~66 GB BF16 | Apache-2.0 |
| 9 | `ISTA-DASLab/DeepSeek-V4.1-Flash-1017-GSQ-RCO-Coder-GGUF` | 197B (compressed) | Coder-tuned, compressed GGUF of DeepSeek-V4.1-Flash | Puts DeepSeek-V4.1-class coding on a much smaller box | ~120 GB (GGUF size per listing) | n/s |
| 10 | `peculiar-ragdoll/Tiel-Coder-35B-A3B-GGUF` | 35B / 3B | Community coder fine-tune of Qwen4-35B-A3B | Trending. Unverified community model | ~21 GB Q4 | n/s |

## 2. General chat and reasoning LLMs (ranked by AA Intelligence Index)

| # | Model (HF repo) | Params (total / active) | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `moonshotai/Kimi-K3.1-Pro` | 2.8T / 104B | General, reasoning, coding, 1M context | AA 47, the top open model | ~1.5 TB | Custom |
| 2 | `Amazon-FMR/Ergo` | 1.1T / 55B | General, reasoning, 1M context | AA 38 | ~660 GB Q4 / ~1.1 TB FP8 | n/s |
| 3 | `tencent/Hy4` | 774B / 50.2B | General, reasoning, 1M context | AA 35 | ~465 GB Q4 | n/s |
| 4 | `inclusionAI/Ling-3.2-flash` | 560B / 25B | General, 1M context | AA 33 | ~340 GB Q4 | n/s |
| 5 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 552B / 16B | General, reasoning, agents | AA 32 | ~330 GB Q4 | n/s |
| 6 | `thinkingmachines/Inkling-2-Small` | 594B / 17B | General, 1M context | AA 31 | ~360 GB Q4 | n/s |
| 7 | `mistralai/Mistral-Large-4-1T-A52B` | 1.1T / 52B | General, multilingual, 1M context | AA 26 | ~660 GB Q4 | n/s |
| 8 | `Qwen/Qwen4-35B-A3B` | 35B / 3B | General, vision, thinking and non-thinking modes | AA 25, the best "single GPU" model on the list | ~35 GB Q4 | Apache-2.0 |
| 9 | `reflection/Beam-1.0-501B-A23B` | 501B / 23B | General, 1M context | AA 18 | ~300 GB Q4 | n/s |
| 10 | `nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16` | 120B / 12B | General plus vision, 1M context | AA 14. NVIDIA-optimized and easy to serve | ~72 GB Q4 / ~240 GB BF16 | n/s (NVIDIA open model license, typical) |

Honorable mention: `IFM/K2-Horizon-375B-A23B`, 375B / 23B, 524k context, AA 18, ~225 GB Q4.

## 3. Summarization

The HF `summarization` tag is still dominated by 2021–2023 seq2seq models (BART/T5/PEGASUS). In practice people now
summarize with long-context instruct LLMs. The list below mixes both kinds. None of the LLMs advertises summarization
specifically, so the ranking reflects context length and quality per GB.

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `Qwen/Qwen4-35B-A3B` | 35B / 3B | Long-document summaries and Q&A, 1M context | Best quality per GB. Fast with 3B active | ~35 GB Q4 plus KV cache (large at long context) | Apache-2.0 |
| 2 | `thinkingmachines/Inkling-2-Mini` | 26.4B / 3.4B | Long-context and multimodal summaries (PDF pages as images), 1M context | LongBench v2 66.9% *(self-reported)* | **card:** 32 GB+ | Apache-2.0 |
| 3 | `Qwen/Qwen3-Coder-30B-A3B-Instruct` / Qwen3 30B-A3B class | 30B / 3B | Mid-size summarizer | Cheap and fast on one GPU | ~18 GB Q4 | Apache-2.0 |
| 4 | `nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16` | 120B / 12B | Summarizes long, mixed text and image documents | 1M context | ~72 GB Q4 | n/s |
| 5 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 552B / 16B | Highest-quality open summaries | AA 32, 1M context | ~330 GB Q4 | n/s |
| 6 | `inclusionAI/Ling-3.2-flash` | 560B / 25B | Large-scale long-context summarization | AA 33 | ~340 GB Q4 | n/s |
| 7 | `ibm-granite/granite-docling-v2-2b` | ~3B | Converts PDF/DOCX to clean Markdown **before** summarizing (pipeline step) | Small and document-structure aware | ~6 GB BF16, CPU-capable | n/s (Granite is usually Apache-2.0) |
| 8 | `facebook/bart-large-cnn` (classic) | 0.4B | Dedicated abstractive summarizer, ~1k-token input | Runs on CPU, deterministic, tiny | ~1.6 GB FP32 | MIT |
| 9 | `google/pegasus-xsum` / `google/pegasus-large` (classic) | 0.57B | One-sentence or short news summaries | Runs on CPU | ~2.3 GB FP32 | Apache-2.0 |

Only 9 entries here; we found no tenth model worth listing. Seen only as benchmark comparators on the Inkling card, and
not verified on HF: **Gemma 4 31B** and **Qwen3.8-27B**. Both are dense mid-size models that would also suit this list
(~19 GB at Q4).

## 4. Image generation and editing

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `Qwen/Qwen-Image-2.1` | 7B (BF16) | Text-to-image and editing with up to 10 reference images; up to 2048² and 2752×1536 | Native RGBA transparency, multi-reference editing, accurate text rendering | ~16–24 GB BF16 incl. text encoder (est.). CPU offload supported. GGUF: `unsloth/Qwen-Image-2.1-Turbo-GGUF` | Qwen Research License |
| 2 | `black-forest-labs/FLUX.2-klein-9B` | 9B plus 8B Qwen3 text encoder | Text-to-image plus single and multi-reference editing; 4-step distilled | Sub-second generation; generation and editing in one model | **card:** ~29 GB VRAM (RTX 4090+). FP8 repo available | FLUX Non-Commercial (gated) |
| 3 | `ideogram-ai/Ideogram-4.6-dev` | 9.3B | Editing and text-to-image up to 4096²; 12 steps, no CFG | #1 on the Rapidata multi-step edit leaderboard *(self-reported)*. Precise targeted edits | **card:** bf16 38 GB; fp8 21 GB and nf4 14 GB both fit a 24 GB GPU | Non-commercial; commercial OK under $1M revenue |
| 4 | `black-forest-labs/FLUX.2-dev` | 32B | High-end generation and editing | The largest FLUX.2 model, with top quality | ~64 GB BF16 / ~32 GB FP8 (est.) | n/s (FLUX dev is usually non-commercial) |
| 5 | `black-forest-labs/FLUX.2-klein-4B` | 4B | Small text-to-image and editing | Runs on consumer GPUs, permissive license | ~13 GB incl. encoder (est.) | Apache-2.0 (per the klein-9B card) |
| 6 | `Qwen/Qwen-Image-Edit-2511` | 20B | Instruction-based image editing | Strong text-in-image editing | ~40 GB BF16 / ~20 GB FP8 (est.) | n/s |
| 7 | `Tongyi-MAI/Z-Image-Turbo` | 6B | Fast text-to-image | Few-step and fast; popular for local use | ~12–16 GB (est.) | n/s |
| 8 | `krea/Krea-2-Turbo` (and `Krea-2-Raw`) | 13B | Text-to-image | Aesthetic, photoreal outputs; Turbo for speed, Raw for fine-tuning | ~26 GB BF16 / ~13 GB FP8 (est.) | n/s |
| 9 | `nvidia/Nemotron-Labs-Image-30B-A3B` | 33B MoE / 3B active | Text-to-image | MoE diffusion, so faster per step than its size suggests | ~66 GB BF16 (est.) | n/s |
| 10 | `black-forest-labs/FLUX.1-Kontext-dev` | 12B | Context-aware image editing | Mature ecosystem (ComfyUI, LoRAs) | ~24 GB BF16 / ~12 GB FP8 (est.) | FLUX Non-Commercial |

## 5. Video ("movie") generation

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `Lightricks/LTX-2.5` | 22B DiT | Text-to-video and image-to-video **with synchronized audio**; up to 1920×1088, 121 frames; 4K via upscaler | Joint audio and video, native multi-shot, 8-step distilled checkpoint | ~44 GB BF16; FP8 plus CPU offload fits a 24–32 GB GPU (est.). NVFP4 build for Blackwell. GGUF: `unsloth/LTX-2.5-GGUF` | LTX-2.x Community (free under $10M revenue) |
| 2 | `Wan-AI/Wan2.2-T2V-A14B` | 27B MoE / 14B active | Text-to-video, 480p and 720p | Best-known open text-to-video family; two-expert MoE | ~54 GB BF16 / ~28 GB FP8 (est.). Offload or GGUF for 24 GB | Apache-2.0 (family card) |
| 3 | `Wan-AI/Wan2.2-I2V-A14B` | 27B MoE / 14B active | Image-to-video, 480p and 720p | Strong motion and prompt following | Same as above | Apache-2.0 (family card) |
| 4 | `Wan-AI/Wan2.2-TI2V-5B` | 5B dense | Text-to-video plus image-to-video, 720p at 24 fps | 5 s of 720p in under 9 min on one consumer GPU | **card:** ≥24 GB with offload; 80 GB without. GGUF: `QuantStack/Wan2.2-TI2V-5B-GGUF` | Apache-2.0 |
| 5 | `nvidia/MiniMax-H3-NVFP4` | 26B (NVFP4) | Text-to-video | NVFP4 quantization, so fast on Blackwell | ~15–18 GB (NVFP4, est.); Blackwell GPU needed | n/s |
| 6 | `Pika-Labs/Pika-H3-Flex` | 33B | Image-to-video | Newly open-weighted commercial-grade model | ~66 GB BF16 (est.) | n/s |
| 7 | `IFM/FastPAN2` | 30B | Text-to-video | Trending new release | ~60 GB BF16 (est.) | n/s |
| 8 | `SulphurAI/Sulphur-2-base` | 9B | Text-to-video base model (good for fine-tuning) | Mid-size; GGUF of the v3 model: `Abiray/Sulphur-3-GGUF` (20B) | ~18 GB BF16 (est.) | n/s |
| 9 | `Lightricks/LTX-2.3` | n/s | Image-to-video (predecessor to 2.5) | Stable, wide ComfyUI support | n/s | LTX-2.x Community |
| 10 | `Wan-AI/Wan2.1-T2V-1.3B` | 1.3B | Small text-to-video at 480p | The low-VRAM option | ~8 GB (est.) | Apache-2.0 |

Older models still trending: `tencent/HunyuanVideo`, `zai-org/CogVideoX-2b`, `Lightricks/LTX-Video`, and
`stabilityai/stable-video-diffusion-img2vid-xt`. `wanvideo/wan-3-0-video` is listed, but we could not confirm it has
open weights, so it is left out.

## 6. Speech-to-text (STT / ASR)

WER is word error rate (lower is better). RTFx is the inverse real-time factor (higher is faster). The figures come from
the HF Open ASR Leaderboard dataset and the Cohere card's table. The two sources use different runs, so compare figures
only within one source.

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `Edge0/ARK-ASR-3B` | 3B | Transcription | **#1 on the Open ASR Leaderboard, mean WER 4.76** | ~6–8 GB FP16 (est.) | n/s |
| 2 | `OpenMOSS-Team/MOSS-Transcribe-preview-2B` | 2B | Transcription | Leaderboard WER 4.87 | ~4–6 GB (est.) | n/s |
| 3 | `CohereLabs/cohere-transcribe-2.0` | 2B | 14 languages; word timestamps (10 ms), forced alignment, language ID, verbatim and clean modes | 9-set avg WER 4.97 and RTFx 8,718 *(card)*. Accurate **and** very fast | ~4–6 GB FP16 (est.) | Apache-2.0 |
| 4 | `OpenMOSS-Team/MOSS-Transcribe-Diarize` | n/s | Transcription **plus speaker diarization** | Leaderboard WER 5.17; answers "who said what" in one model | n/s | n/s |
| 5 | `Qwen/Qwen3-ASR-1.7B` | 1.7B | 30 languages plus 22 Chinese dialects; language ID; streaming via vLLM | Broadest language and dialect coverage. Leaderboard WER 5.76 | ~4–5 GB FP16 (est.) | Apache-2.0 |
| 6 | `nvidia/NVIDIA-Nemotron-3.5-Transcribe-30B-A4B` | 30B / 4B MoE | High-accuracy transcription | 9-set WER 6.13 (Cohere table) | ~60–68 GB BF16 (est.) | n/s |
| 7 | `CohereLabs/cohere-transcribe-2.0-nano` | 0.45B | Same features as cohere-transcribe-2.0 | **Fastest: RTFx 20,472**, WER 5.77 | ~1–2 GB (est.), CPU-friendly | Apache-2.0 |
| 8 | `nvidia/parakeet-tdt-0.6b-v3` | 0.6B | 25 European languages; punctuation, timestamps, long audio (up to 3 h), streaming via NeMo | Very fast, with a small footprint. WER 6.34 *(card)* | **card:** ≥2 GB RAM | CC-BY-4.0 |
| 9 | `Qwen/Qwen3-ASR-0.6B` | 0.6–0.9B | Small multilingual ASR with streaming | WER 7.07 (Cohere table) | ~2 GB (est.) | Apache-2.0 (family) |
| 10 | `openai/whisper-large-v3` | 1.55B | Multilingual (~99 languages) transcription and translation (baseline) | Largest ecosystem (faster-whisper, whisper.cpp). WER 8.24 | ~10 GB (OpenAI's figure for large); ~3–4 GB with faster-whisper int8 | MIT |

For diarization, pair any of these with `pyannote/speaker-diarization-community-1`.

## 7. Text-to-speech (TTS)

The TTS Arena page did not load, so this ranking is based on HF trending position and model-card claims.

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `Qwen/Qwen3-TTS-12Hz-1.7B-Base` | 1.7B | 3-second voice cloning from reference audio and transcript; streaming; 10 languages | Seed-TTS WER zh 0.77 / en 1.24 *(card)* | ~4–6 GB (est.) | Apache-2.0 (family) |
| 2 | `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` / `-VoiceDesign` | 1.7B | 9 preset voices with style and emotion instructions / a voice created from a text description | **~97 ms end-to-end latency** *(card)*; streams from the first character | ~4–6 GB (est.) | Apache-2.0 |
| 3 | `openbmb/VoxCPM2` | 2B | 30 languages; voice design and cloning; streaming; 48 kHz | Studio-quality 48 kHz output. RTF 0.13 with Nano-vLLM | **card:** ~8 GB | Apache-2.0 |
| 4 | `fishaudio/s2-pro` | 5B (4B + 0.4B AR) | 80+ languages; inline `[tag]` emotion and prosody control; streaming via SGLang | Production-grade: TTFA ~100 ms, RTF 0.195 | ~10–12 GB BF16 (est.) | Fish Audio Research (non-commercial) |
| 5 | `k2-fsa/OmniVoice` | 0.6B | **600+ languages**; zero-shot cloning; voice design; `[laughter]` and other non-verbal tags | Widest language coverage. Very fast (RTF 0.025) | ~2 GB (est.) | Code Apache-2.0; weights CC-BY-NC |
| 6 | `bosonai/higgs-tts-3-4b` | ~4–5B | Expressive TTS | Trending new release | ~10 GB BF16 (est.) | n/s |
| 7 | `ResembleAI/chatterbox` | n/s (~0.5B) | Voice cloning with emotion-exaggeration control | Popular, easy to self-host | ~2–4 GB (est.) | n/s (MIT historically) |
| 8 | `hexgrad/Kokoro-82M` | 82M | Fast, lightweight TTS with preset voices | Runs **on CPU** in real time; 14M downloads | <1 GB, CPU | n/s (Apache-2.0 historically) |
| 9 | `Zyphra/ZONOS3-Mini` | 0.9B | Expressive TTS and cloning | Small and trending | ~2 GB (est.) | n/s |
| 10 | `fishaudio/drama-3` | 36B | Large expressive and dramatic speech model | The largest open TTS on the trending list | ~72 GB BF16 / ~22 GB Q4 (est.) | n/s |

Also trending: `BreezeBlue/Breeze-TTS-2` (3B), `meituan-longcat/LongCat-AudioDiT2-NAR-3.5B`, `inclusionAI/Ming-3.0-tts-0.5B`,
`ai4bharat/IndicF5` (Indic languages), and `Supertone/supertonic-3`.

## 8. Vision-language (image and document understanding)

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `moonshotai/Kimi-K3.1-Pro` | 2.8T / 104B | Frontier multimodal | Top open model overall | ~1.5 TB | Custom |
| 2 | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | 552–763B | Image plus text reasoning | AA 32 | ~330+ GB Q4 | n/s |
| 3 | `nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16` | 120B / 12B | Vision-language, 1M context | Single 8-GPU node, or ~72 GB at Q4 | ~72 GB Q4 | n/s |
| 4 | `Qwen/Qwen4-35B-A3B` | 35B / 3B | Image and video input | Strongest single-GPU VLM | ~35 GB Q4 | Apache-2.0 |
| 5 | `thinkingmachines/Inkling-2-Mini` | 26.4B / 3.4B | Image plus text | OmniDocBench 92.8, MMMU-Pro 74.9, ScreenSpot-Pro 76.5 *(self-reported)* | **card:** 32 GB+ | Apache-2.0 |
| 6 | `google/medgemma-2-26B-A4B-it` | 26B / 4B | Medical images and text | Domain-tuned for medicine | ~16 GB Q4 (est.) | n/s (Health AI Developer Foundations terms, typical) |
| 7 | `ibm-granite/granite-docling-v2-2b` | ~3B | Converts documents to structured Markdown/JSON | Tiny; layout, tables and formulas | ~6 GB, CPU-capable | n/s |

## 9. Embeddings (RAG and search)

The MTEB leaderboard did not render, so this ranking is based on card scores and HF trending position.

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `Qwen/Qwen3-Embedding-8B` | 8B | Text embeddings; 32–4096 dims (MRL); 32k context; 100+ languages | MTEB multilingual 70.58, English v2 75.22 *(card, mid-2025)* | ~16 GB BF16 / ~5 GB Q4 (est.) | Apache-2.0 |
| 2 | `tencent/WeMM-Embedding-Omni-*` (0.9B / 3B / 5B / 9B / 35B-A3B) | 0.9–36B | **Omni** embeddings: text, image and audio in one vector space | Choice of five sizes | ~2–72 GB depending on size (est.) | n/s |
| 3 | `Qwen/Qwen3-Embedding-4B` | 4B | Text embeddings, 2560 dims | Balanced choice | ~8 GB BF16 (est.) | Apache-2.0 (family) |
| 4 | `mistralai/Mistral-Multimodal-Embed-1B` | 1B | Text and image embeddings | Small multimodal retriever | ~2 GB (est.) | n/s |
| 5 | `google/embeddinggemma-2` | 0.7B | Text embeddings, on-device | Small and multilingual | ~1.5 GB, CPU-capable | n/s (Gemma terms) |
| 6 | `Qwen/Qwen3-Embedding-0.6B` | 0.6B | Text embeddings, 1024 dims | Quality per MB | ~1.2 GB, CPU-capable | Apache-2.0 (family) |
| 7 | `microsoft/harrier-oss-v1-0.6b` | 0.6B | Text embeddings | New open release from Microsoft | ~1.2 GB | n/s |
| 8 | `BAAI/bge-small-en-v1.5` | 33M | English text embeddings | Tiny and fast; 39M downloads | ~150 MB, CPU | MIT |

## 10. OCR and document parsing (relevant to `paddleocr-docker` and `ocria-docker`)

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `zai-org/GLM-OCR` | 0.9B | Text, formulas and tables, plus JSON key-information extraction | **OmniDocBench v1.5 94.62, #1** *(self-reported)*. Serves via vLLM, SGLang or Ollama | ~2–3 GB (est.), small enough for CPU | MIT |
| 2 | `baidu/Unlimited-OCR-2` | 3B | **Multi-page** whole-document parsing in a single request (Oct 2026) | Sliding-window attention handles long documents | ~6–8 GB BF16 (est.); tested on A800-80GB; SGLang recommended | MIT |
| 3 | `deepseek-ai/DeepSeek-OCR-2` | 3B | OCR and document-to-Markdown | Optical context compression; strong on dense pages | ~6–8 GB (est.) | n/s (v1 was MIT) |
| 4 | `datalab-to/chandra-ocr-2` | 5B | Layout-aware OCR (tables, forms, handwriting) | High accuracy on complex layouts | ~10 GB BF16 (est.) | n/s (often OpenRAIL-style) |
| 5 | `llamaindex/OCRia-1` | 5B | Document OCR and parsing | From LlamaIndex; fits RAG pipelines | ~10 GB (est.) | n/s |
| 6 | `jinaai/jina-ocr-v1` | 3B | OCR | From the Jina retrieval stack | ~6 GB (est.) | n/s |
| 7 | `ibm-granite/granite-docling-v2-2b` | ~3B | PDF to DoclingDocument/Markdown | Structure-preserving output | ~6 GB, CPU-capable | n/s |
| 8 | `datalab-to/surya-ocr-2.5` | 0.7B | Line-level OCR in 90+ languages, plus layout | Light enough for CPU | ~1.5 GB | n/s |
| 9 | `xiaomi-research/Xiaomi-OCR-0` | 0.9B | OCR | New small model | ~2 GB (est.) | n/s |
| 10 | `tiiuae/Falcon-OCR` | 0.3B | OCR | Smallest on the list | <1 GB, CPU | n/s |

## 11. Machine translation

No current WMT 2026 leaderboard was available; the only translation-leaderboard Spaces we found are stale. The ranking
below uses HF trending position plus each card's own results. The cards report different metrics (COMET-22, MetricX,
judge scores), so **do not compare scores across rows**.

| # | Model (HF repo) | Params | What it does | Strength | Memory needed | License |
|---|---|---|---|---|---|---|
| 1 | `tencent/Hy-MT3-30B-A3B` | 30B / 3B MoE | Text translation in ~100 languages; image translation through an OCR cascade; focus on game localization | Most-downloaded MT model right now (the GGUF has 151k downloads). Card claims the best overall result among the models it evaluated | ~60 GB BF16 / ~18 GB Q4 (est.). GGUF available | Apache-2.0 |
| 2 | `CohereLabs/North-Small-Translate-1.0` | 218B / 25B MoE | Text translation, 50 languages; optional agentic multi-pass mode | WMT26 all-languages score 83.60, or 84.36 with multi-pass *(self-reported)* | **card:** BF16 8×H100; FP8 4×H100; W4A16 (`-w4a16`, ~125 GB) 2×H100 or 1×B200 | CC-BY-NC-4.0, gated |
| 3 | `google/translategemma-27b-it` | 27B dense (Gemma 3) | Text translation in 55 languages, plus translating text found in images | WMT24++ MetricX 3.09 / COMET 84.4; WMT25 MQM 5.86 *(card)* | ~54 GB BF16 / ~17 GB Q4 (est.) | Gemma terms, gated |
| 4 | `IndexTeam/Index-Translate-9B` | 9B (based on Qwen3.5) | **150 languages**; image-to-text translation; follows glossaries and instructions | FLORES COMET-22 0.879; WMT24++ COMET-22 0.860; WMT26 Judge 75.35 *(card)* | **card:** ~24 GB BF16. GGUF and 2B versions available | Apache-2.0 |
| 5 | `pfnet/plamo-3-translate-31b` | 31B | 53 languages; best for **English↔Japanese**; uses context and glossaries; plain or polite Japanese | WMT24++ En→Ja COMET-22 0.880 *(card)* | **card:** BF16 63.5 GB, FP8 32.3 GB, W4A16 17.2 GB, Q4_K_M 19.5 GB | PLaMo Community License (commercial use needs registration) |
| 6 | `tencent/Hy-MT3-7B` | 8B | Text translation, ~100 languages | Mid-size member of the Hy-MT3 family | ~16 GB BF16 / ~5 GB Q4 (est.) | Apache-2.0 |
| 7 | `tencent/Hy-MT3-1.8B` (also `-GGUF`, `-FP8`) | 1.8B | Small text translator | Card claims it beats Microsoft Translator and Qwen-MT-Flash on general translation | ~4 GB BF16, CPU-capable (est.) | n/s |
| 8 | `google/translategemma-4b-it` | 4B | Text and image translation, 55 languages | WMT24++ MetricX 5.32 / COMET 81.6 (from the 27B card) | ~8 GB BF16 (est.) | Gemma terms, gated |
| 9 | `sarvamai/sarvam-translate` | 4B (Gemma 3) | Document-level translation for **22 Indian languages ↔ English**, 8k context | Indic specialist | ~8 GB BF16 (est.) | GPL-3.0 |
| 10 | `facebook/nllb-200-3.3B` (classic) | 3.3B | Sentence-level translation between **~200 languages** | Widest coverage, including low-resource languages; runs on CPU (also `nllb-200-distilled-600M`) | ~7 GB FP16 (est.) | CC-BY-NC-4.0 |

**Speech and real-time translation:** `tencent/Hy-SimulMT-30B-A3B` translates simultaneously, as the speaker goes.
The Index-Translate card names two more families: `IndexTeam/Index-Echo-S2TT-2B/-9B` turns speech into translated
subtitles, and `IndexTeam/Index-Echo-S2ST-2B/-9B` translates speech to speech in the source speaker's voice. None of
these cards were opened. No SeamlessM4T successor appeared on the trending lists.
**Other trending models:** `pfnet/plamo-3-translate-8b/2b`, `IndexTeam/Index-Translate-2B`, `ai4bharat/indictrans2-*`,
and `software-mansion/versorMT-EU10`. The Index card names a preview `Index-Translate-35B-A3B` with WMT26 Judge 76.76,
but we did not verify it on HF.

---

## NVIDIA DGX Spark (128 GB unified memory): what fits

Facts that shape what runs well on a Spark:
- It has a GB10 Grace-Blackwell chip and **128 GB of LPDDR5x memory shared by the CPU and GPU**. About 110–115 GB is
  realistically usable for weights plus KV cache.
- Memory bandwidth is **~273 GB/s**, much lower than a discrete GPU. Token generation is limited by bandwidth: tokens
  per second ≈ 273 ÷ (active params × bytes per param). That makes **MoE models with few active parameters (A3B, A12B)
  the sweet spot**. For example, a 3B-active model in FP8 generates at roughly 50–80 tok/s, while a dense 27B model in
  BF16 manages only ~5 tok/s. Image and video diffusion is compute-bound, so it runs but is slower than on an RTX 4090
  or 5090.
- The chip is Blackwell, so it supports **NVFP4** and FP8. Prefer NVFP4 or FP8 checkpoints where they exist.
- The CPU is **ARM64 (aarch64)**. Docker images must be `linux/arm64`; use NVIDIA's NGC containers or the arm64 builds of
  vLLM, SGLang and llama.cpp. Many x86-only images will not run.
- Two Sparks linked with ConnectX-7 give 256 GB, enough for models up to about 200–230 GB at 4-bit.

| Category | Fits on one Spark (recommended precision) | Needs 2 Sparks (256 GB) | Too big |
|---|---|---|---|
| Coding | **Qwen3-Coder-Next** (FP8 ~80 GB, 3B active, so fast), **Qwen4-35B-A3B** (FP8 ~57 GB, or BF16 ~115 GB, tight), Qwen3-Coder-30B-A3B (BF16 ~61 GB), Inkling-2-Mini (NVFP4 ~20 GB), Qwen2.5-Coder-32B (FP8, slow because dense) | DeepSeek-V4.1-Flash Coder GGUF (~120 GB) | Kimi-K3.1-Pro, GLM-5.3, DeepSeek-V4.1-Flash full |
| General LLM | **Nemotron-3.5-Super-VL-120B-A12B** (NVFP4/Q4 ~65–72 GB), Qwen4-35B-A3B | K2-Horizon-375B-A23B (Q4 ~225 GB, tight) | Ergo, Hy4, Ling-3.2, Mistral-Large-4, Beam, Kimi |
| Summarization | Qwen4-35B-A3B and Inkling-2-Mini (leave headroom for a long-context KV cache), Nemotron-3.5-Super, granite-docling, BART/PEGASUS | — | DeepSeek-V4.1-Flash, Ling-3.2-flash |
| Image | **All 10**, including FLUX.2-dev in BF16 (~64 GB) and Nemotron-Labs-Image-30B-A3B (~66 GB) | — | — |
| Video | **All 10**: LTX-2.5 BF16, Wan2.2-A14B BF16 (no offload needed), MiniMax-H3-NVFP4 (native on Blackwell), Pika-H3-Flex, FastPAN2. Expect slower renders than on an RTX 5090 | — | — |
| Speech-to-text | **All 10**, including Nemotron-Transcribe-30B-A4B in BF16 | — | — |
| Text-to-speech | **All 10**, including fishaudio/drama-3 36B (FP8 ~36 GB) | — | — |
| Vision-language | Qwen4-35B-A3B, Inkling-2-Mini, Nemotron-3.5-Super-VL (NVFP4), medgemma-2-26B-A4B, granite-docling | — | Kimi, DeepSeek-V4.1-Flash |
| Embeddings | **All**, including Qwen3-Embedding-8B and WeMM-Embedding-Omni-35B-A3B | — | — |
| OCR | **All 10** | — | — |
| Translation | **Hy-MT3-30B-A3B** (BF16 ~60 GB, fast), translategemma-27b (BF16), plamo-3-translate-31b (FP8 32 GB), Index-Translate-9B, all the small models | North-Small-Translate W4A16 (~125 GB) | North-Small-Translate BF16/FP8 |

**A suggested all-in-one Spark stack, run concurrently** (≈105 GB in total):

| Model | Role | Memory |
|---|---|---|
| Qwen3-Coder-Next | Coding agent | NVFP4 ~45 GB |
| Qwen4-35B-A3B | Chat, vision and summarization | NVFP4 ~32 GB |
| Hy-MT3-7B | Translation | FP8 ~8 GB |
| cohere-transcribe-2.0 | Speech-to-text | ~5 GB |
| Qwen3-TTS-1.7B | Text-to-speech | ~5 GB |
| GLM-OCR | OCR | ~3 GB |
| Qwen3-Embedding-4B | Embeddings | ~8 GB |

Load image and video models on demand rather than keeping them resident.

---

## Quick hardware guide

| Your hardware | Good picks |
|---|---|
| CPU only / 8–16 GB RAM | Kokoro-82M, parakeet-tdt-0.6b-v3, cohere-transcribe-2.0-nano, GLM-OCR, surya-ocr, bge-small, Qwen3-Embedding-0.6B, bart-large-cnn |
| 24 GB GPU (RTX 3090/4090) | Qwen3-Coder-30B-A3B (Q4), Ideogram-4.6-dev (fp8/nf4), FLUX.2-klein-4B, Wan2.2-TI2V-5B (offload), LTX-2.5 (fp8 + offload), VoxCPM2, Qwen3-TTS, cohere-transcribe-2.0 |
| 48 GB GPU | Qwen4-35B-A3B (Q4), Inkling-2-Mini, Qwen3-Coder-Next (Q4, tight), FLUX.2-klein-9B, Wan2.2-A14B (FP8) |
| **NVIDIA DGX Spark, 128 GB unified (ARM64)** | Qwen3-Coder-Next (FP8), Qwen4-35B-A3B (FP8), Nemotron-3.5-Super-120B (NVFP4), Hy-MT3-30B-A3B, FLUX.2-dev, LTX-2.5, Wan2.2-A14B (BF16), and every STT, TTS, OCR and embedding model. Prefer low-active-param MoE models; see the section above |
| 80–96 GB GPU (H100 / RTX PRO 6000) | Qwen3-Coder-Next (FP8), Nemotron-3.5-Super-120B (Q4), FLUX.2-dev (BF16), Nemotron-Transcribe-30B |
| Multi-GPU node (8×H100/H200) | GLM-5.3, DeepSeek-V4.1-Flash, Hy4, Ling-3.2-flash, Ergo (FP8/Q4) |
| Cluster | Kimi-K3.1-Pro, Mistral-Large-4 1T |
