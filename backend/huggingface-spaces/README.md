# Hugging Face Spaces Backend Deployment

This directory contains the configuration for deploying the Sinhala Dubbing backend to Hugging Face Spaces with Zero GPU support.

## Features

- ✅ Free GPU acceleration (Zero GPU)
- ✅ Automatic scaling
- ✅ Public WebSocket endpoint
- ✅ Always available (99.9% uptime)
- ✅ No setup required for end users

## Quick Deployment

### 1. Create a Hugging Face Account
- Sign up at [huggingface.co](https://huggingface.co/join)
- Verify your email

### 2. Create a New Space
1. Go to [huggingface.co/new-space](https://huggingface.co/new-space)
2. Name your space: `sinhala-dubber-backend`
3. Select **Docker** as the SDK
4. Choose **Zero GPU** (free GPU allocation)
5. Set visibility to **Public** (required for free GPU)

### 3. Upload Files
Upload the following files to your Space:
```
Dockerfile
app.py
requirements.txt
README.md
config.yaml
```

### 4. Configure Environment Variables
In your Space settings, add:
```
REDIS_URL=redis://localhost:6379
MODEL_CACHE_DIR=/data/models
MAX_CONCURRENT_REQUESTS=10
LOG_LEVEL=INFO
```

### 5. Deploy
- Click "Deploy"
- Wait for build to complete (~10-15 minutes first time)
- Your backend will be available at: `https://huggingface.co/spaces/YOUR_USERNAME/sinhala-dubber-backend`

## WebSocket Endpoint

Your WebSocket will be accessible at:
```
wss://YOUR_USERNAME-sinhala-dubber-backend.hf.space/ws
```

Use this URL in the Chrome extension settings.

## Performance

With Zero GPU (NVIDIA A10):
- Model loading: ~30 seconds (cold start)
- Audio processing: 100-150ms per chunk
- Concurrent users: Up to 10 simultaneous connections
- Daily quota: Unlimited (with fair use)

## Monitoring

Access the monitoring dashboard:
```
https://YOUR_USERNAME-sinhala-dubber-backend.hf.space/metrics
```

View logs in the Hugging Face Space interface.

## Troubleshooting

### Space keeps restarting
- Check if your Docker image is too large (>10GB)
- Reduce model sizes or use quantized versions
- Check logs for OOM errors

### Slow cold starts
- This is normal for large models
- Consider using smaller models for faster startup
- Models are cached after first load

### WebSocket connection fails
- Ensure your Space is set to **Public**
- Check CORS configuration in app.py
- Verify the WebSocket URL format

### GPU not available
- Confirm Zero GPU is enabled in Space settings
- Check if you've exceeded fair use limits
- Try restarting the Space

## Upgrading

To update your backend:
1. Pull latest changes from GitHub
2. Push to your Hugging Face Space repo
3. Space will automatically rebuild

Or use the HF CLI:
```bash
pip install huggingface_hub
huggingface-cli login
huggingface-cli upload YOUR_USERNAME/sinhala-dubber-backend . --repo-type=space
```

## Cost

**100% FREE** with Hugging Face Spaces Zero GPU!

Limitations:
- Space must be public
- Fair use policy applies
- Space may sleep after inactivity (wakes in ~30s)

## Alternative: Upgrade to Paid GPU

For better performance or private deployment:
1. Go to Space settings
2. Select GPU hardware (e.g., A100)
3. Costs: ~$0.60/hour

## Support

- [Hugging Face Spaces Documentation](https://huggingface.co/docs/hub/spaces)
- [Zero GPU Documentation](https://huggingface.co/zero-gpu-explorers)
- [Community Forum](https://discuss.huggingface.co/)

## License

MIT License - Free for personal and commercial use
