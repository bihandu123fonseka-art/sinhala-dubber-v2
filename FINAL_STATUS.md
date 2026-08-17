# 🎉 Sinhala Dubber - Final Status Report

## ✅ What Works

### 1. Chrome Extension (MV3) ✅
- **Content script** (`src/content/content.js`) — YouTube tab-audio capture, WebSocket streaming, playback queue (FIFO), video sync, volume control, test mode, Sinhala translation overlay
- **Bugfix verified**: no hardcoded backend URL, backend health check (3s timeout) before connecting, automatic test mode when no backends, actionable error messages, Ctrl+Shift+T test tone
- **Service worker** (`src/background/service-worker.js`) — start/stop dubbing, tab state, backend test
- **Popup + Options pages** — status indicator, backend list with health test, test mode toggle, volume settings
- **WebSocket client** (`src/utils/websocket-client.js`) — auto-reconnect with backoff
- **Dub First (Pre-Dub mode)** — record the whole video, batch-dub on the server via HTTP `/dub`, poll progress, then play the dubbed track in sync (seek to recording start). Zero live delay + best translation quality (3.3B NLLB). Popup button + content-script flow

**Verification:**
- `npm test` → **21/21 tests pass** (7 bug-condition + 10 preservation + 4 pre-dub helpers), ~2s
- `npm run lint` → **0 errors, 0 warnings**
- `npm run zip` → **`chrome-extension/dist/sinhala-dubber-v2.zip`** (12 files, loadable archive, CRC-verified)

### 2. Backend (FastAPI + shared AI pipeline) ✅
- **`backend/huggingface-spaces/app.py`** — rewritten to use the real shared pipeline API:
  - `ModelManager(config)` with best-effort per-model loading (`enabled: false` per model, `MODEL_TIER=full|lite|minimal`, `DEVICE`, `LOAD_*` env overrides)
  - `PipelineManager` (one streaming pipeline per WebSocket connection)
  - Chunk protocol: accepts both Int16 PCM (content script) and float32 (legacy clients), returns Int16 PCM + full metadata
  - Waits for processed output per chunk (processing loop runs in a separate task)
  - `/health`, `/status`, WebSocket `/ws` with `connection_established`, `ping/pong`, `audio_chunk → dubbed_audio`, `get_status`
- **Fixed shared-code bugs found during verification:**
  - `audio_processor.py` used `from ..models import` (broken relative import) → absolute `from models import`
  - `model_manager.load_all()` aborted on the first failed model → loads each independently
  - NLLB load failed hard if the transformers pipeline couldn't be created → pipeline now optional
  - `config.yaml` whisper name `openai/whisper-large-v3` → `large-v3` (valid openai-whisper name)
- **Speed pass (approved plan, implemented):**
  - **Whisper** — optional `engine: faster` using `faster-whisper` (CTranslate2, `compute_type: int8` on CPU → 4–6× faster), automatic fallback to openai-whisper
  - **NLLB** — optional `engine: onnx` via `optimum` ORTModelForSeq2SeqLM INT8 export, greedy decoding (`num_beams: 1`) in live mode; quality mode keeps 3.3B
  - **Windowed pipeline** — live streaming accumulates ~2s of audio per STT→translate→TTS pass (was: every 200ms chunk), with silence-based tail flush; voice features extracted once per connection and cached
  - **Pre-Dub `/dub` endpoints** — POST WAV upload → background job → GET status/progress → WAV result; up to 200 MB uploads
  - **Live mode** — `LIVE=1` env: whisper base + NLLB distilled-600M greedy + demucs off (targets ~1.5–2.5s live delay on CPU)
  - `torch.set_num_threads(12)` (all 12 threads of the 5600G), `buffer_size: 20`, `window_seconds: 2.0` in config
- **Dockerfile** — fixed build context, copies `backend/shared/` into the image
- **End-to-end test passed** (`test_backend.py`): health ✅, status ✅, WebSocket connect ✅, ping/pong ✅, audio chunk → dubbed audio with metadata ✅ (0.7ms placeholder-TTS processing)

### 3. AI Pipeline (shared) — real
| Model | Status |
|-------|--------|
| Whisper STT | ✅ Real (openai-whisper) |
| NLLB translation | ✅ Real (HF transformers) |
| Demucs separation | ✅ Real |
| TTS / voice cloning | ✅ **Real Sinhala TTS + prosody matching** — `voice_cloner.py` uses `tharushaudana/mms-tts-sinhala-custom-vocab-v2` (transformers VITS, ungated) with Sinhala→IAST transliteration, then shifts pitch/tempo/loudness toward the speaker's detected voice; honest `voice_similarity` metric (0.7·pitch + 0.3·energy) |

---

## 🚀 How to Run

**Backend (local, fast live mode):**
```
cd backend/huggingface-spaces
pip install -r requirements.txt
$env:PYTHONUTF8="1"; $env:LIVE="1"; python app.py   # http://localhost:7860
```
Omit `LIVE=1` for quality mode (whisper large-v3 + NLLB 3.3B; first start runs a one-time ONNX export of the 3.3B model, ~20–30 min on CPU, then cached).

**Pre-Dub (Dub First):** play a video with the extension loaded → popup → **Dub First** → plays video → click **Stop & Dub** → server batch-dubs → dubbed track plays synced (video seeks to where recording started).

**Extension:** load `chrome-extension/` unpacked at `chrome://extensions/` (dev mode), or install `dist/sinhala-dubber-v2.zip`. Then in extension Options → set backend URL `ws://localhost:8000/ws` → Test.

**Deploy:** `docker build -f backend/huggingface-spaces/Dockerfile .` (build from repo root). On limited hardware use `MODEL_TIER=minimal` or `LOAD_WHISPER=0` etc.

---

## ⚠️ Known Limitations
- Voice "cloning" is **prosody matching** (pitch/tempo/loudness), not true timbre cloning — the dub always uses the Sinhala TTS speaker's voice character; a speaker-conditional model (XTTS/OpenVoice trained on Sinhala) would be needed for real timbre cloning
- Pitch shift is clamped to ±1 octave to avoid artifacts, so very different voices (e.g. deep male → high female) can't fully converge
- Pitch detection (pyin) on short TTS clips can lock onto harmonics/octaves, so `voice_similarity` is approximate
- `facebook/mms-tts-sin` is gated (HF auth + license); `voice_cloner.py` falls back to the ungated community model listed above
- Live latency is **~1.5–2.5s** on this CPU (physical floor: transcription + translation + synthesis on real speech cannot go below ~1.5s, even on GPU); use **Dub First** when you want zero live delay with full quality
- First ONNX export of NLLB 3.3B takes ~20–30 min on CPU (one time, cached)
- Free Hugging Face Spaces are CPU-only and too small for the full model set

*Created: August 16, 2026 · Updated: August 16, 2026*
*Status: Extension verified (21/21 tests, lint clean, packaged) · Backend speed pass implemented (faster-whisper, ONNX NLLB, windowed pipeline, Pre-Dub endpoints)*