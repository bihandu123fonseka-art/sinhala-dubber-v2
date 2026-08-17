# Bugfix Requirements Document

## Introduction

The Sinhala Dubber Chrome Extension fails to establish WebSocket connections and cannot play dubbed audio. Users experience "WebSocket connection timeout" errors, preventing the core dubbing functionality from working. This bug has **critical severity** as it renders the entire extension unusable.

The root causes are:
1. **Expired ngrok tunnel** - Free ngrok tunnels expire after 2 hours or when the Colab session disconnects
2. **Hardcoded backend URL** - Extension connects to a hardcoded expired URL (`wss://unshaven-awaken-preacher.ngrok-free.dev/ws`)
3. **No health check mechanism** - Extension attempts connection without verifying backend availability
4. **Untested audio playback system** - Cannot verify if the audio playback queue works independently of backend

This bugfix implements backend URL configuration, health checks, and test mode to ensure reliable audio dubbing.

---

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN extension starts dubbing THEN the system attempts to connect to hardcoded expired ngrok URL `wss://unshaven-awaken-preacher.ngrok-free.dev/ws`

1.2 WHEN WebSocket connection fails due to expired ngrok tunnel THEN the system shows "WebSocket connection timeout" error after 10 seconds

1.3 WHEN ngrok URL is expired THEN the system provides no guidance to user about updating backend URL

1.4 WHEN extension attempts WebSocket connection THEN the system does not verify if backend is alive before connecting

1.5 WHEN audio playback system needs testing THEN the system has no way to test audio independently without backend connection

1.6 WHEN backends array is empty in storage THEN the system falls back to hardcoded expired URL instead of entering test mode

1.7 WHEN user wants to configure backend URL THEN the system provides no settings UI to update backend URL

1.8 WHEN WebSocket connection fails THEN the system shows technical error messages like "WebSocket connection timeout" without actionable guidance

### Expected Behavior (Correct)

2.1 WHEN extension starts dubbing AND backends array is empty THEN the system SHALL automatically enter test mode and play demo audio

2.2 WHEN WebSocket connection fails due to unreachable backend THEN the system SHALL show user-friendly error message with instructions to check backend URL or enable test mode

2.3 WHEN user needs to configure backend URL THEN the system SHALL provide settings UI to add/update backend URLs

2.4 WHEN extension attempts WebSocket connection THEN the system SHALL first perform health check to verify backend is reachable

2.5 WHEN audio playback system needs testing THEN the system SHALL provide test mode that plays demo audio without backend connection

2.6 WHEN user presses Ctrl+Shift+T keyboard shortcut THEN the system SHALL play test audio to verify audio playback system works

2.7 WHEN backend health check fails THEN the system SHALL show error message like "Backend is offline. Check URL in settings or enable Test Mode"

2.8 WHEN test mode is enabled THEN the system SHALL skip WebSocket connection and play demo audio every 3 seconds

### Unchanged Behavior (Regression Prevention)

3.1 WHEN WebSocket connection succeeds to valid backend THEN the system SHALL CONTINUE TO send audio chunks and receive dubbed audio as before

3.2 WHEN dubbed audio is received from backend THEN the system SHALL CONTINUE TO decode and play audio through playback queue

3.3 WHEN video playback time jumps (seeking/pausing) THEN the system SHALL CONTINUE TO clear audio queue to maintain sync

3.4 WHEN user clicks dubbing button THEN the system SHALL CONTINUE TO toggle dubbing on/off

3.5 WHEN dubbing is active and valid backend is connected THEN the system SHALL CONTINUE TO show status with latency metrics and translation overlay

3.6 WHEN audio playback queue has items THEN the system SHALL CONTINUE TO process queue in order without overlap

3.7 WHEN volume adjustment is requested THEN the system SHALL CONTINUE TO adjust outputGainNode volume between 0-200%

3.8 WHEN media stream is captured from YouTube tab THEN the system SHALL CONTINUE TO process audio through ScriptProcessor node at 16kHz sample rate
