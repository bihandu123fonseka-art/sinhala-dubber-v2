# 🎙️ Sinhala Dubber - Google Colab Backend

Run the Sinhala Dubber backend on **free Google Colab GPU** as an alternative to Hugging Face Spaces.

## 🌟 Why Use Colab?

- ✅ **100% Free** - No credit card required
- ✅ **Free GPU** - T4 GPU (16GB VRAM) with free tier
- ✅ **Easy Setup** - Just click and run
- ✅ **No Installation** - Runs in browser
- ✅ **Automatic Failover** - Works as backup when HF Spaces is down

## 🚀 Quick Start

### Method 1: Using the Notebook (Recommended)

1. **Open the notebook:**
   - Click here: [![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/yourusername/sinhala-dubber-v2/blob/main/backend/google-colab/sinhala_dubber_colab.ipynb)
   - Or upload `sinhala_dubber_colab.ipynb` to Google Colab

2. **Enable GPU:**
   - Click `Runtime` → `Change runtime type`
   - Select `T4 GPU` from the Hardware accelerator dropdown
   - Click `Save`

3. **Run all cells:**
   - Click `Runtime` → `Run all`
   - Wait 5-10 minutes for models to load

4. **Copy the WebSocket URL:**
   - Look for the ngrok URL in the output (e.g., `https://abc123.ngrok.io`)
   - Convert to WebSocket: `wss://abc123.ngrok.io/ws`

5. **Use in Chrome extension:**
   - Open extension settings
   - Add the WebSocket URL to backend list
   - Start dubbing!

### Method 2: Using the Python Script

If you prefer running the script directly:

```bash
# In Colab notebook
!git clone https://github.com/yourusername/sinhala-dubber-v2.git
%cd sinhala-dubber-v2/backend/google-colab

# Install dependencies
!pip install -r requirements.txt

# Run server
!python colab_server.py
```

Then use ngrok separately to expose the port.

## 📋 Features

### Included
- ✅ Full AI pipeline (Whisper, NLLB, Demucs, TTS)
- ✅ Real-time WebSocket server
- ✅ Public URL via ngrok
- ✅ Automatic model loading
- ✅ GPU acceleration
- ✅ Health monitoring endpoints

### API Endpoints

- **WebSocket:** `wss://your-url.ngrok.io/ws` - Real-time audio processing
- **Health:** `https://your-url.ngrok.io/health` - Check server status
- **Status:** `https://your-url.ngrok.io/status` - Detailed metrics
- **Docs:** `https://your-url.ngrok.io/docs` - API documentation

## ⚙️ Configuration

### ngrok Authentication (Optional)

For longer sessions (default is 2 hours), get a free ngrok account:

1. Sign up at https://dashboard.ngrok.com/signup
2. Get your auth token from https://dashboard.ngrok.com/get-started/your-authtoken
3. In the notebook, uncomment and add:
   ```python
   ngrok.set_auth_token("YOUR_TOKEN_HERE")
   ```

### Model Selection

By default, uses the best models for quality. To use faster/smaller models:

```python
# In the notebook, modify the model loading:
state.model_manager = ModelManager(
    whisper_model="base",  # Options: tiny, base, small, medium, large-v3
    nllb_model="facebook/nllb-200-distilled-600M"  # Smaller/faster
)
```

## 📊 Performance

### GPU Performance (T4)

| Metric | Value |
|--------|-------|
| Latency | 150-200ms |
| Throughput | 5-7 chunks/sec |
| Concurrent Connections | Up to 3 |
| Memory Usage | ~14GB VRAM |

### Free Tier Limits

- **Session Duration:** 12 hours maximum
- **Idle Timeout:** 90 minutes
- **GPU Availability:** May queue during peak hours
- **Network:** ngrok free tier = 2 hour sessions

## 🔧 Troubleshooting

### "No GPU available"

**Solution:** Enable GPU runtime
- Runtime → Change runtime type → T4 GPU → Save

### "Models taking too long to load"

**Normal:** First load takes 5-10 minutes to download models
**Tip:** Models are cached, subsequent runs are faster

### "ngrok session expired"

**Solution:** Re-run the ngrok cell to get a new URL
**Better:** Add ngrok auth token (see Configuration above)

### "Connection refused"

**Check:**
1. Server is running (look for "✅ Server is running!")
2. Using the correct WebSocket URL (`wss://` not `https://`)
3. Colab tab is still open

### "Out of memory"

**Solutions:**
1. Use smaller models (see Configuration)
2. Reduce concurrent connections
3. Restart runtime: Runtime → Restart runtime

### "Models not loading"

**Solutions:**
1. Check internet connection
2. Restart runtime and try again
3. Try smaller models
4. Check Colab logs for specific error

## 🔄 Automatic Reconnection

The Chrome extension automatically handles:
- Server restarts
- URL changes
- Connection drops
- Failover to other backends

Just copy the new URL to extension settings when you restart.

## 💡 Tips & Best Practices

### For Best Performance

1. **Use T4 GPU** (not CPU)
2. **Keep tab open** - Colab stops when tab closes
3. **Monitor connection** - Check status in notebook output
4. **Restart if slow** - Runtime → Restart runtime

### For Longer Sessions

1. **Get ngrok token** - Extends session beyond 2 hours
2. **Upgrade Colab Pro** - No timeouts, better GPUs (optional, $10/month)
3. **Keep active** - Interact with Colab every hour to prevent idle timeout

### For Multiple Users

Each user should:
1. Run their own Colab notebook
2. Get their own ngrok URL
3. Use their own WebSocket connection

**Note:** Free tier supports 1-3 concurrent connections per notebook.

## 🆚 Comparison with Hugging Face Spaces

| Feature | Colab | HF Spaces |
|---------|-------|-----------|
| Cost | Free | Free |
| GPU | T4 (16GB) | T4 or A10G |
| Session Limit | 12 hours | Unlimited |
| Idle Timeout | 90 minutes | None |
| Setup Time | 5-10 min | One-time deploy |
| Public URL | ngrok (temporary) | Permanent |
| Best For | Personal use | Production |

**Recommendation:** Use HF Spaces as primary, Colab as backup.

## 📝 Advanced Usage

### Running Custom Models

```python
# Load custom Whisper model
from models import WhisperSTT
whisper = WhisperSTT(model_name="medium")
whisper.load()

# Use in pipeline
state.model_manager.whisper = whisper
```

### Monitoring Performance

```python
# Get real-time stats
stats = state.pipeline_manager.get_global_stats()
print(f"Active pipelines: {stats['active_pipelines']}")
print(f"Avg latency: {stats['avg_latency_ms']}ms")
```

### Debugging

```python
# Enable debug logging
import logging
logging.getLogger().setLevel(logging.DEBUG)

# Check model status
print(state.model_manager.get_status())

# Check GPU memory
import torch
print(f"VRAM used: {torch.cuda.memory_allocated()/1e9:.2f}GB")
```

## 🔐 Security Notes

### Public URLs

- ngrok URLs are public (anyone with URL can connect)
- URLs change on restart (not persistent)
- No authentication by default

### For Private Use

Add authentication to the WebSocket endpoint:

```python
from fastapi import Header, HTTPException

@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Header(None)
):
    if token != "YOUR_SECRET_TOKEN":
        raise HTTPException(401, "Unauthorized")
    # ... rest of code
```

## 📚 Resources

- **ngrok Dashboard:** https://dashboard.ngrok.com/
- **Colab FAQ:** https://research.google.com/colaboratory/faq.html
- **GPU Availability:** https://colab.research.google.com/signup/pricing
- **Model Hub:** https://huggingface.co/models

## 🐛 Known Issues

1. **Colab disconnects after 12 hours** - This is a hard limit
   - **Workaround:** Restart and copy new URL

2. **ngrok free tier expires after 2 hours** - Free plan limit
   - **Workaround:** Add auth token or restart tunnel

3. **Models not found** - Repository not cloned properly
   - **Workaround:** Check git clone step, use notebook method

4. **Slow GPU allocation** - Peak usage times
   - **Workaround:** Try different time or upgrade to Colab Pro

## 🤝 Contributing

Found a bug or have an improvement? Please open an issue or PR!

## 📄 License

Same as main project (MIT License)

## 🆘 Support

- **Issues:** https://github.com/yourusername/sinhala-dubber-v2/issues
- **Discussions:** https://github.com/yourusername/sinhala-dubber-v2/discussions
- **Colab Help:** https://colab.research.google.com/notebooks/intro.ipynb

---

**Happy Dubbing! 🎉**
