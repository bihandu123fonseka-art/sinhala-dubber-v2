# Contributing to Sinhala Dubber

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## 🌟 Ways to Contribute

- 🐛 **Report bugs** - File detailed bug reports
- 💡 **Suggest features** - Share ideas for improvements
- 📝 **Improve documentation** - Help make docs clearer
- 🔧 **Fix issues** - Submit pull requests
- 🌍 **Translate** - Help with i18n and localization
- 🎨 **Design** - Improve UI/UX
- 🧪 **Test** - Test on different platforms and browsers

## 🚀 Getting Started

### 1. Fork the Repository

Click the "Fork" button at the top right of the repository page.

### 2. Clone Your Fork

```bash
git clone https://github.com/YOUR_USERNAME/sinhala-dubber-v2.git
cd sinhala-dubber-v2
```

### 3. Set Up Development Environment

**Backend:**
```bash
cd backend/shared
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

**Extension:**
```bash
cd chrome-extension
npm install
```

### 4. Create a Branch

```bash
git checkout -b feature/your-feature-name
# or
git checkout -b fix/your-bug-fix
```

## 📋 Development Guidelines

### Code Style

**Python:**
- Follow PEP 8
- Use Black for formatting: `black .`
- Use flake8 for linting: `flake8 .`
- Use type hints
- Add docstrings

```python
def process_audio(audio_chunk: np.ndarray, sample_rate: int = 16000) -> dict:
    """
    Process audio chunk through the pipeline.
    
    Args:
        audio_chunk: Audio data as numpy array
        sample_rate: Sample rate in Hz
        
    Returns:
        Dictionary containing processed results
    """
    pass
```

**JavaScript:**
- Use ES6+ features
- Use async/await over callbacks
- Add JSDoc comments
- Use Prettier for formatting

```javascript
/**
 * Send audio chunk to backend
 * @param {ArrayBuffer} audioData - Audio chunk data
 * @param {number} chunkId - Unique chunk identifier
 * @returns {Promise<Object>} Processed audio result
 */
async function sendAudioChunk(audioData, chunkId) {
    // Implementation
}
```

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
type(scope): subject

body

footer
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting)
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

**Examples:**
```
feat(backend): add caching for translations

Implement Redis-based caching to reduce translation latency
for repeated phrases.

Closes #123
```

```
fix(extension): resolve WebSocket reconnection issue

The extension now properly handles WebSocket disconnections
and attempts automatic reconnection with exponential backoff.

Fixes #456
```

### Testing

**Backend Tests:**
```bash
cd backend
pytest tests/ -v
pytest tests/ --cov=. --cov-report=html
```

**Extension Tests:**
```bash
cd chrome-extension
npm test
npm run test:watch
```

**Write tests for:**
- New features
- Bug fixes
- Edge cases
- Critical paths

### Pull Request Process

1. **Update Documentation**
   - Add/update README if needed
   - Update API docs for backend changes
   - Add comments for complex code

2. **Test Thoroughly**
   - Run all tests locally
   - Test manually on Chrome
   - Test on different OS if possible

3. **Create Pull Request**
   - Fill out the PR template completely
   - Link related issues
   - Add screenshots/videos for UI changes
   - Request review from maintainers

4. **Address Review Comments**
   - Respond to all comments
   - Make requested changes
   - Push updates to your branch

5. **Merge**
   - Maintainers will merge after approval
   - Delete your branch after merge

## 🐛 Reporting Bugs

Use the [Bug Report Template](.github/ISSUE_TEMPLATE/bug_report.md)

**Include:**
- Clear description
- Steps to reproduce
- Expected vs actual behavior
- Screenshots/videos
- Environment details:
  - OS and version
  - Chrome version
  - Extension version
  - Backend used (HF/Colab/Local)

## 💡 Suggesting Features

Use the [Feature Request Template](.github/ISSUE_TEMPLATE/feature_request.md)

**Include:**
- Clear description
- Use case / problem it solves
- Proposed solution
- Alternatives considered
- Additional context

## 🏗️ Project Structure

```
sinhala-dubber-v2/
├── backend/
│   ├── shared/          # Shared utilities and models
│   ├── huggingface-spaces/  # HF Spaces deployment
│   ├── google-colab/    # Colab notebook
│   └── local-server/    # Local server app
├── chrome-extension/
│   ├── src/
│   │   ├── background/  # Service worker
│   │   ├── content/     # Content scripts
│   │   ├── popup/       # Popup UI
│   │   ├── options/     # Settings page
│   │   └── utils/       # Shared utilities
│   └── assets/          # Icons and resources
├── docs/                # Documentation
└── tests/               # Test files
```

## 🎯 Priority Areas

We especially welcome contributions in these areas:

### High Priority
- [ ] Improve Sinhala TTS quality
- [ ] Optimize GPU memory usage
- [ ] Add more backend options
- [ ] Improve voice cloning accuracy
- [ ] Add support for more video platforms

### Medium Priority
- [ ] Better error handling
- [ ] Performance optimizations
- [ ] UI/UX improvements
- [ ] Mobile support
- [ ] Offline mode improvements

### Low Priority
- [ ] Additional language support
- [ ] Advanced settings
- [ ] Analytics dashboard
- [ ] Theme customization

## 📞 Communication

- **Discord**: [Join our community](link)
- **GitHub Discussions**: For questions and discussions
- **GitHub Issues**: For bugs and feature requests
- **Email**: dev@example.com (for security issues)

## 🔒 Security Issues

**DO NOT** create public issues for security vulnerabilities.

Instead, email security@example.com with:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

We'll respond within 48 hours.

## 📜 Code of Conduct

### Our Pledge

We pledge to make participation in our project a harassment-free experience for everyone, regardless of age, body size, disability, ethnicity, gender identity and expression, level of experience, nationality, personal appearance, race, religion, or sexual identity and orientation.

### Our Standards

**Positive behavior:**
- Using welcoming and inclusive language
- Being respectful of differing viewpoints
- Gracefully accepting constructive criticism
- Focusing on what is best for the community
- Showing empathy towards other community members

**Unacceptable behavior:**
- Trolling, insulting/derogatory comments, personal attacks
- Public or private harassment
- Publishing others' private information
- Other conduct which could reasonably be considered inappropriate

### Enforcement

Violations may result in:
1. Warning
2. Temporary ban
3. Permanent ban

Report violations to: conduct@example.com

## 🎓 Learning Resources

### Backend Development
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [PyTorch Tutorials](https://pytorch.org/tutorials/)
- [Hugging Face Course](https://huggingface.co/course)

### Extension Development
- [Chrome Extension Docs](https://developer.chrome.com/docs/extensions/)
- [Web Audio API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API)
- [WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)

### AI/ML
- [Speech Processing](https://github.com/seaniezhao/torch_audiomentations)
- [Voice Cloning](https://github.com/CorentinJ/Real-Time-Voice-Cloning)
- [Translation Models](https://github.com/facebookresearch/fairseq)

## 🏆 Recognition

Contributors will be:
- Listed in README.md
- Mentioned in release notes
- Invited to project discussions
- Given credit in documentation

Top contributors may be invited as maintainers!

## ❓ Questions?

Feel free to:
- Open a [GitHub Discussion](link)
- Join our [Discord](link)
- Email us at dev@example.com

## 📝 License

By contributing, you agree that your contributions will be licensed under the MIT License (see LICENSE file for details).

---

**Thank you for contributing to Sinhala Dubber! 🎉**
