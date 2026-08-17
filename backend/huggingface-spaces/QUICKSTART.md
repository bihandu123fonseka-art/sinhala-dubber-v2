# Quick Start Guide - Hugging Face Spaces Backend

## 🚀 Deploy to Hugging Face Spaces

### Option 1: Automated Deployment (Recommended)

```bash
cd backend/huggingface-spaces
chmod +x deploy.sh
./deploy.sh
```

The script will:
- Check if you're logged in to Hugging Face
- Create a new Space (or update existing)
- Upload all files
- Start the build process

### Option 2: Manual Deployment

1. **Create a new Space**
   - Go to [huggingface.co/new-space](https://huggingface.co/new-space)
   - Name: `sinhala-dubber-backend`
   - SDK: Docker
   - Hardware: Zero GPU (free)
   - Visibility: Public

2. **Upload files**
   ```bash
   git clone https://huggingface.co/spaces/YOUR_USERNAME/sinhala-dubber-backend
   cd sinhala-dubber-backend
   
   # Copy files
   cp ../path/to/app.py .
   cp ../path/to/Dockerfile .
   cp ../path/to/requirements.txt .
   cp ../path/to/config.yaml .
   
   # Commit and push
   git add .
   git commit -m "Initial deployment"
   git push
   ```

3. **Wait for build**
   - First build takes ~10-15 minutes
   - Check logs at your Space page
   - GPU will be allocated after build completes

## 🧪 Local Testing

### Prerequisites
```bash
# Python 3.10+
python --version

# CUDA (optional, for GPU testing)
nvidia-smi
```

### Install Dependencies

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install requirements
pip install -r requirements.txt
```

### Start Redis (required for caching)

**Linux/Mac:**
```bash
redis-server
```

**Windows:**
```bash
# Download Redis from https://github.com/microsoftarchive/redis/releases
# Or use WSL
wsl redis-server
```

**Docker:**
```bash
docker run -d -p 6379:6379 redis:alpine
```

### Run the Server

```bash
python app.py
```

The server will start on `http://localhost:8000`

### Test the Server

**In another terminal:**
```bash
# Test HTTP endpoints
curl http://localhost:8000/health
curl http://localhost:8000/status

# Run test script
python test_backend.py
```

### Access Documentation

Open your browser:
- API Docs: http://localhost:8000/docs
- Metrics: http://localhost:8000/metrics

## 🔌 Test WebSocket Connection

### Using Python

```python
import asyncio
import websockets
import json

async def test():
    uri = "ws://localhost:8000/ws"
    async with websockets.connect(uri) as ws:
        # Receive connection message
        msg = await ws.recv()
        print(json.loads(msg))
        
        # Send ping
        await ws.send(json.dumps({"type": "ping"}))
        
        # Receive pong
        msg = await ws.recv()
        print(json.loads(msg))

asyncio.run(test())
```

### Using wscat (Node.js tool)

```bash
# Install wscat
npm install -g wscat

# Connect
wscat -c ws://localhost:8000/ws

# Send message
> {"type": "ping"}
```

## 📊 Monitor Performance

### GPU Usage
```bash
# Watch GPU usage
watch -n 1 nvidia-smi

# Check memory
python -c "import torch; print(f'GPU Memory: {torch.cuda.memory_allocated()/1e9:.2f}GB')"
```

### Server Logs
```bash
# Follow logs
tail -f /var/log/sinhala-dubber.log

# Or check stdout
python app.py 2>&1 | tee server.log
```

### Metrics Dashboard
```bash
# Install Prometheus (optional)
prometheus --config.file=prometheus.yml

# View metrics
curl http://localhost:8000/metrics
```

## 🐛 Troubleshooting

### Port Already in Use
```bash
# Find process using port 8000
lsof -i :8000

# Kill it
kill -9 <PID>

# Or use different port
PORT=8080 python app.py
```

### Redis Connection Failed
```bash
# Check Redis is running
redis-cli ping

# Should return "PONG"
```

### CUDA Out of Memory
```python
# Use smaller models in config.yaml
models:
  whisper:
    model_name: "openai/whisper-medium"  # Instead of large
  nllb:
    model_name: "facebook/nllb-200-distilled-600M"  # Instead of 3.3B
```

### Models Not Loading
```bash
# Clear cache and retry
rm -rf /data/models/*
rm -rf /data/cache/*
python app.py
```

## 🔧 Configuration

### Environment Variables

Create `.env` file:
```bash
cp .env.example .env
nano .env
```

Edit values:
```env
PORT=8000
LOG_LEVEL=debug
MAX_CONCURRENT_REQUESTS=5
```

### Model Configuration

Edit `config.yaml`:
```yaml
models:
  whisper:
    model_name: "openai/whisper-large-v3"
    compute_type: "float16"  # or "int8" for less memory
```

## 📦 Docker Deployment

### Build Image
```bash
docker build -t sinhala-dubber-backend .
```

### Run Container
```bash
docker run -d \
  -p 8000:7860 \
  --gpus all \
  -v $(pwd)/data:/data \
  --name sinhala-dubber \
  sinhala-dubber-backend
```

### Check Logs
```bash
docker logs -f sinhala-dubber
```

## 🚦 Next Steps

1. ✅ Backend is running
2. 📝 Note your WebSocket URL
3. 🔌 Configure Chrome extension to use this backend
4. 🧪 Test with actual YouTube videos

## 📞 Need Help?

- Check [Troubleshooting Guide](../../docs/TROUBLESHOOTING.md)
- Open [GitHub Issue](https://github.com/yourusername/sinhala-dubber-v2/issues)
- Join [Discord Community](https://discord.gg/your-invite)

---

**Happy Dubbing! 🎙️**
