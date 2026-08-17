---
title: Sinhala Dubber Backend
emoji: 🎬
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Sinhala Dubber Backend

FastAPI + WebSocket backend for the Sinhala Dubber Chrome extension.

- `/health` — health check
- `/status` — model & pipeline status
- `/ws` — WebSocket endpoint (audio chunks in, dubbed audio out)