# Sinhala Dubber Backend - HuggingFace Space

## Quick Deploy (5 minutes)

### Step 1: Create HuggingFace Account
1. Go to: https://huggingface.co/join
2. Sign up (use Google/GitHub for quick signup)

### Step 2: Create a New Space
1. Go to: https://huggingface.co/new-space
2. Fill in:
   - **Owner**: Your username
   - **Space name**: `sinhala-dubber` (or any name)
   - **License**: MIT
   - **Select the Space SDK**: **Docker**
   - **Space hardware**: CPU basic - 2 vCPU - 16GB (FREE)
3. Click **Create Space**

### Step 3: Upload Files
Upload these 3 files to your Space:
1. `Dockerfile`
2. `requirements.txt`
3. `app.py`

### Step 4: Wait for Build
- The Space will automatically build (takes ~3-5 minutes)
- You'll see "Building..." status
- Wait until it shows "Running"

### Step 5: Get Your WebSocket URL
Once running, your URL will be:
```
wss://YOUR_USERNAME-sinhala-dubber.hf.space/ws
```

For example:
- If your username is `john123`
- Your URL is: `wss://john123-sinhala-dubber.hf.space/ws`

### Step 6: Test
Visit: `https://YOUR_USERNAME-sinhala-dubber.hf.space/health`

You should see:
```json
{"status":"healthy","backend":"huggingface","models_loaded":true}
```

### Step 7: Add to Chrome Extension
1. Chrome → `chrome://extensions/`
2. Sinhala Dubber → Options
3. Add backend with your WebSocket URL
4. Test connection
5. Go to YouTube!

## Files Included
- `app.py` - FastAPI server with WebSocket endpoint
- `Dockerfile` - Container configuration
- `requirements.txt` - Python dependencies

## This is a placeholder backend
Currently echoes audio back. Future versions will add:
- Whisper speech-to-text
- NLLB translation
- Voice cloning TTS
- Audio separation with Demucs
