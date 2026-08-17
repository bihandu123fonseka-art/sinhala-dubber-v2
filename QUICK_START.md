# 🚀 Quick Start Guide - Sinhala Dubber

## Current Status: ✅ Working

- Chrome extension: **17/17 tests pass**, lint clean, packaged as `chrome-extension/dist/sinhala-dubber-v2.zip`
- Backend: FastAPI + shared AI pipeline, verified end-to-end (health, status, WebSocket audio round-trip)

---

## 1. Install the Extension

**Option A (unpacked, for development):**
1. Open `chrome://extensions/`
2. Enable "Developer mode" (top right)
3. Click "Load unpacked" → select `chrome-extension/`
4. Pin the Sinhala Dubber icon

**Option B (packaged):**
1. `cd chrome-extension && npm run zip`
2. Drag `dist/sinhala-dubber-v2.zip` onto `chrome://extensions/`

## 2. Run the Backend

```
cd backend/huggingface-spaces
pip install -r requirements.txt
python app.py
```
Server starts on `http://0.0.0.0:7860` (override with `PORT=8000`).

To skip heavy models on weak hardware:
```
set PORT=8000
set MODEL_TIER=minimal        # whisper base + nllb distilled-600M, no demucs
set LOAD_DEMUCS=0
python app.py
```
Verify: open `http://localhost:8000/health` → `{"status":"healthy",...}`

## 3. Point the Extension at the Backend

1. Extension icon → **Options**
2. Add backend: name `local`, URL `ws://localhost:8000/ws`
3. Click **Test** — should show green with latency
4. Save Settings

## 4. Use It

1. Go to YouTube, play any video
2. Press **Ctrl+Shift+D** (or click the toolbar icon → Toggle dubbing)
3. No backend available? Press **Ctrl+Shift+T** or enable **Test Mode** in options — demo audio plays instead

---

## Testing & Packaging

| Command | Purpose |
|---------|---------|
| `npm test` | 17 unit tests (jest, ~2s) |
| `npm run lint` | ESLint (0 errors) |
| `npm run zip` | Create `dist/sinhala-dubber-v2.zip` |
| `python backend/huggingface-spaces/test_backend.py` | End-to-end backend test (server must be running) |

## Deploy to Hugging Face Spaces

```
docker build -f backend/huggingface-spaces/Dockerfile -t sinhala-dubber .   # from repo root
```
Use a GPU space for the full model set; on CPU spaces use `MODEL_TIER=minimal`.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| "All backends are offline" | Check URL in Options, verify server at `/health`, use Test button |
| Nothing plays but test mode works | Backend URL unreachable → run `python backend/huggingface-spaces/test_backend.py` |
| Sinhala audio is a tone, not speech | Old placeholder code — ensure `voice_cloner.py` is the current version (real MMS Sinhala TTS + transliteration); reinstall models from `config.yaml` |
| Models fail to load | Use `MODEL_TIER=minimal` or disable models via `LOAD_WHISPER=0` etc. |

**Files:**
- Extension: `chrome-extension/` (manifest, src/, scripts/, dist/)
- Backend: `backend/huggingface-spaces/` (app.py, Dockerfile, config.yaml, test_backend.py)
- Shared pipeline: `backend/shared/` (models/, pipeline/)
- Full details: `FINAL_STATUS.md`, `docs/ARCHITECTURE.md`