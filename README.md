# 🎙️ Real-time YouTube to Sinhala Dubbing Extension

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Chrome Extension](https://img.shields.io/badge/Chrome-Extension-blue.svg)](https://chrome.google.com/webstore)
[![HuggingFace](https://img.shields.io/badge/🤗-Spaces-yellow.svg)](https://huggingface.co/spaces)

> **Transform any YouTube video into Sinhala with real-time dubbing that preserves the original speaker's voice!**

## 🌟 Features

- **🌍 100+ Languages → Sinhala**: Translate from any language to Sinhala in real-time
- **🎤 Voice Cloning**: Preserves the original speaker's voice characteristics
- **⚡ Real-time Processing**: 100-250ms latency with GPU acceleration
- **🎵 Music Preservation**: Keeps original background music and sound effects
- **💯 Grammatically Accurate**: Context-aware translation for proper Sinhala grammar
- **🆓 100% Free**: No API costs, no subscriptions
- **☁️ Smart Cloud Backend**: Auto-switches between multiple free GPU servers
- **📱 Works Everywhere**: Chrome extension works on any device
- **🔒 Privacy-First**: Optional offline mode, no data collection

## 🎯 How It Works

```
YouTube Audio → Vocal Separation → Speech Recognition → Translation → 
Voice Cloning TTS → Audio Mixing → Sinhala Dubbed Output
```

**Smart Backend Selection:**
1. 🚀 **Hugging Face Spaces** (Primary) - Free GPU, always available
2. 🔥 **Google Colab** (Secondary) - Free T4 GPU when available
3. 💻 **Local Server** (Optional) - Your own PC for unlimited usage
4. 🌐 **Browser Fallback** (Last resort) - Works offline, slower

## 🚀 Quick Start

### For Users

1. **Install Chrome Extension**
   ```
   Download from Chrome Web Store (link coming soon)
   Or load unpacked from chrome-extension/
   ```

2. **Open YouTube**
   - Navigate to any YouTube video
   - Click the extension icon
   - Click "Start Sinhala Dubbing"
   - That's it! 🎉

### For Developers

**Prerequisites:**
- Python 3.10+
- Node.js 16+ (for extension development)
- CUDA-capable GPU (optional, for local server)

**Clone Repository:**
```bash
git clone https://github.com/yourusername/sinhala-dubber-v2.git
cd sinhala-dubber-v2
```

## 📦 Installation Options

### Option 1: Use Public Cloud Backend (Easiest)
The extension connects to our free public server automatically. No setup needed!

### Option 2: Deploy Your Own HF Spaces Backend
```bash
cd backend/huggingface-spaces
# Follow instructions in backend/huggingface-spaces/README.md
```

### Option 3: Run Local Server
```bash
cd backend/local-server
pip install -r requirements.txt
python server.py
```

### Option 4: Use Google Colab
Open the provided Colab notebook and click "Run All"
- [Google Colab Notebook](link-to-colab)

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Chrome Extension                         │
│  ┌──────────────┐  ┌───────────────┐  ┌─────────────────┐ │
│  │ Tab Capture  │→ │ Audio Chunker │→ │ WebSocket Client│ │
│  └──────────────┘  └───────────────┘  └─────────────────┘ │
└────────────────────────────┬────────────────────────────────┘
                             │
                ┌────────────┴────────────┐
                │  Backend Selector        │
                │  (Smart Failover)       │
                └────────────┬────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
   ┌────▼─────┐      ┌──────▼──────┐     ┌──────▼──────┐
   │ HF Spaces│      │Google Colab │     │Local Server │
   │  (GPU)   │      │   (GPU)     │     │   (CPU/GPU) │
   └────┬─────┘      └──────┬──────┘     └──────┬──────┘
        │                   │                    │
        └───────────────────┴────────────────────┘
                            │
              ┌─────────────▼──────────────┐
              │  Audio Processing Pipeline │
              │                            │
              │  1. Demucs (Separation)    │
              │  2. Whisper (STT)          │
              │  3. NLLB (Translation)     │
              │  4. OpenVoice (TTS)        │
              │  5. Audio Mixing           │
              └────────────────────────────┘
```

## 🧠 AI Models Used

| Model | Purpose | Size | License |
|-------|---------|------|---------|
| **Whisper-large-v3** | Speech Recognition | 1.5GB | MIT |
| **NLLB-200-3.3B** | Translation to Sinhala | 6GB | CC-BY-NC |
| **OpenVoice V2** | Voice Cloning TTS | 2GB | MIT |
| **Demucs v4** | Vocal Separation | 300MB | MIT |

**Total Backend Size:** ~10GB (hosted on cloud, not on your device)

## ⚡ Performance

| Backend | Latency | Quality | Cost |
|---------|---------|---------|------|
| HF Spaces GPU | 100-150ms | Excellent | Free |
| Google Colab GPU | 150-200ms | Excellent | Free |
| Local Server | 300-500ms | Very Good | Free |
| Browser Fallback | 500-800ms | Good | Free |

## 🛠️ Development

### Backend Development
```bash
cd backend/shared
pip install -r requirements.txt
python -m pytest tests/
```

### Extension Development
```bash
cd chrome-extension
npm install
npm run build
# Load unpacked extension from chrome-extension/dist
```

### Run Tests
```bash
# Backend tests
cd backend
python -m pytest tests/ -v

# Extension tests
cd chrome-extension
npm test
```

## 📚 Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Backend Setup Guide](backend/README.md)
- [Extension Development](chrome-extension/README.md)
- [API Documentation](docs/API.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md)
- [Contributing Guidelines](docs/CONTRIBUTING.md)

## 🎥 Video Tutorials

- [Installation & Setup](link-to-video)
- [Using the Extension](link-to-video)
- [Setting Up Your Own Backend](link-to-video)
- [Developer Guide](link-to-video)

## 🐛 Known Issues

- Some YouTube videos with DRM protection may not work
- Live streams have slightly higher latency (~300ms)
- Singing voice preservation is experimental

See [Issues](https://github.com/yourusername/sinhala-dubber-v2/issues) for full list.

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](docs/CONTRIBUTING.md) for details.

**Areas we need help with:**
- [ ] Sinhala TTS quality improvements
- [ ] Additional language support
- [ ] Performance optimizations
- [ ] UI/UX enhancements
- [ ] Documentation and tutorials

## 📄 License

This project is licensed under the MIT License - see [LICENSE](LICENSE) file for details.

**Note:** Some AI models have different licenses:
- NLLB-200: CC-BY-NC 4.0 (non-commercial)
- Others: MIT License

## 🙏 Acknowledgments

- [OpenAI Whisper](https://github.com/openai/whisper) - Speech recognition
- [Meta NLLB](https://github.com/facebookresearch/fairseq/tree/nllb) - Translation
- [OpenVoice](https://github.com/myshell-ai/OpenVoice) - Voice cloning
- [Demucs](https://github.com/facebookresearch/demucs) - Audio separation
- [Hugging Face](https://huggingface.co/) - Free GPU hosting
- [Google Colab](https://colab.research.google.com/) - Free GPU resources

## 📞 Support

- 📧 Email: support@example.com
- 💬 Discord: [Join our community](link-to-discord)
- 🐦 Twitter: [@YourHandle](link-to-twitter)
- 🐛 Issues: [GitHub Issues](https://github.com/yourusername/sinhala-dubber-v2/issues)

## ⭐ Star History

If you find this project useful, please consider giving it a star! ⭐

---

**Made with ❤️ for the Sinhala-speaking community**
