# WebSocket Connection Timeout Fix - Bugfix Design

## Overview

The Sinhala Dubber Chrome Extension fails when attempting to connect to an expired ngrok backend URL, resulting in "WebSocket connection timeout" errors that prevent the core dubbing functionality from working. This bug renders the extension completely unusable.

This fix addresses the root causes by implementing:
1. **Test Mode** - Automatic fallback to demo audio when no backends are configured, allowing users to verify the audio playback system works independently
2. **Backend Health Check** - Pre-connection ping to verify backend availability before attempting WebSocket connection
3. **Settings UI Enhancement** - User interface for managing backend URLs in the existing options page
4. **Improved Error Messages** - User-friendly guidance with actionable instructions when connections fail
5. **Test Audio System** - Keyboard shortcut (Ctrl+Shift+T) for immediate audio playback verification

The fix ensures users can always test the audio system, receive clear guidance when backends are unavailable, and easily configure backend URLs through the settings UI.

## Glossary

- **Bug_Condition (C)**: The condition that triggers the bug - when the extension attempts to connect to an expired/unreachable ngrok backend URL
- **Property (P)**: The desired behavior when backend is unavailable - clear error message with guidance OR automatic test mode activation
- **Preservation**: Existing WebSocket connection, audio processing, and playback functionality that must remain unchanged when backend is valid
- **Test Mode**: A special mode where the extension skips WebSocket connection and plays demo audio on a 3-second interval to verify audio playback works
- **Health Check**: An HTTP GET request to `/health` endpoint before WebSocket connection to verify backend availability
- **ngrok Tunnel**: A temporary public URL provided by ngrok that expires after 2 hours or when the Google Colab session disconnects
- **Audio Playback Queue**: The FIFO queue in `content.js` that stores decoded audio buffers and plays them sequentially without overlap
- **Backends Array**: Chrome storage array containing backend configurations (name, URL, priority, enabled status)

## Bug Details

### Bug Condition

The bug manifests when the extension attempts to start dubbing with an expired or unreachable backend URL. The `connectWebSocket` function in `content.js` tries to establish a WebSocket connection to a hardcoded URL that no longer exists, resulting in timeout after 10 seconds.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type DubbingStartRequest
  OUTPUT: boolean
  
  RETURN (input.backends.length == 0 OR allBackendsUnreachable(input.backends))
         AND NOT testModeEnabled()
         AND websocketConnectionAttempted()
         AND connectionTimeout()
END FUNCTION

FUNCTION allBackendsUnreachable(backends)
  FOR EACH backend IN backends
    IF backend.enabled AND healthCheck(backend.url) == SUCCESS
      RETURN false
    END IF
  END FOR
  RETURN true
END FUNCTION
```

### Examples

- **Example 1: Empty backends array**
  - User clicks dubbing button
  - `backends` array in Chrome storage is empty
  - System falls back to hardcoded URL `wss://unshaven-awaken-preacher.ngrok-free.dev/ws`
  - Connection times out after 10 seconds
  - **Expected**: Enter test mode automatically and play demo audio
  - **Actual**: Shows "WebSocket connection timeout" error

- **Example 2: Expired ngrok URL**
  - User has configured backend `wss://old-tunnel.ngrok-free.dev/ws`
  - ngrok tunnel expired 2 hours ago when Colab disconnected
  - User clicks dubbing button
  - System attempts WebSocket connection without health check
  - Connection times out after 10 seconds
  - **Expected**: Health check fails, shows "Backend is offline. Check URL in settings or enable Test Mode"
  - **Actual**: Shows "WebSocket connection timeout" error

- **Example 3: User wants to test audio system**
  - User suspects audio playback might be broken
  - User presses Ctrl+Shift+T
  - **Expected**: Immediately plays test tone through audio queue
  - **Actual**: Works correctly (this is a preservation case)

- **Edge Case: All backends disabled**
  - User has 3 backends configured but all are marked `enabled: false`
  - User clicks dubbing button
  - **Expected**: Enter test mode automatically (no enabled backends = empty backends)
  - **Actual**: Falls back to hardcoded URL and times out

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- WebSocket connection and communication when backend URL is valid and reachable
- Audio chunk encoding and transmission to backend via WebSocket
- Dubbed audio decoding and playback through the audio queue system
- Video synchronization logic (detecting time jumps, clearing queue on seek)
- UI elements (dubbing button, status indicator, translation overlay)
- Volume control and audio gain node configuration
- Media stream capture and ScriptProcessor audio processing at 16kHz

**Scope:**
All inputs where a valid, reachable backend URL is provided should be completely unaffected by this fix. This includes:
- Successful WebSocket connections to healthy backends
- Audio chunk transmission and dubbed audio reception
- Audio queue processing and synchronized playback
- Volume adjustments and UI updates
- Keyboard shortcuts for existing functionality

## Hypothesized Root Cause

Based on the bug description and code analysis, the root causes are:

1. **Hardcoded Fallback URL**: In `content.js:startDubbing()`, when `backends` array is empty, the system falls back to:
   ```javascript
   const backendUrl = backend || 'wss://unshaven-awaken-preacher.ngrok-free.dev/ws';
   ```
   This expired URL causes guaranteed connection failures.

2. **No Pre-Connection Health Check**: The `connectWebSocket()` function immediately attempts WebSocket connection without verifying if the backend is reachable:
   ```javascript
   this.websocket = new WebSocket(backendUrl);
   ```
   This wastes 10 seconds on timeout before showing error.

3. **No Test Mode Detection**: The existing test mode check happens too late and doesn't properly handle empty backends:
   ```javascript
   if (testMode || backends.length === 0) {
     // Test mode code
   }
   ```
   But `testMode` is never set in storage, so empty backends array triggers the fallback URL instead.

4. **Cryptic Error Messages**: The error handling shows technical details without actionable guidance:
   ```javascript
   this.updateStatus(`Error: ${error.message}`, 'error');
   ```
   Users see "WebSocket connection timeout" but don't know how to fix it.

5. **Missing Settings UI for Test Mode**: The options page has backend URL management but no test mode toggle:
   - Users can't enable test mode from UI
   - No clear way to verify audio system works independently

## Correctness Properties

Property 1: Bug Condition - Automatic Test Mode Activation

_For any_ dubbing start request where the backends array is empty or all backends are unreachable (after health check), the fixed startDubbing function SHALL automatically enter test mode, skip WebSocket connection, and play demo audio every 3 seconds to verify the audio playback system works.

**Validates: Requirements 2.1, 2.5, 2.8**

Property 2: Bug Condition - Health Check Before Connection

_For any_ dubbing start request where backends are configured, the fixed system SHALL perform an HTTP GET health check to each enabled backend's `/health` endpoint before attempting WebSocket connection, and SHALL only attempt connection if health check succeeds within 3 seconds.

**Validates: Requirements 2.4**

Property 3: Bug Condition - User-Friendly Error Messages

_For any_ WebSocket connection failure, the fixed system SHALL display a user-friendly error message that includes specific guidance such as "Backend is offline. Check URL in settings or enable Test Mode (Ctrl+Shift+T)" instead of technical timeout messages.

**Validates: Requirements 2.2, 2.7**

Property 4: Preservation - Successful Backend Connection

_For any_ dubbing start request where backend health check succeeds, the fixed system SHALL establish WebSocket connection, send audio chunks, receive dubbed audio, and process the audio queue exactly as the original system does, preserving all existing audio processing and playback behavior.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8**

Property 5: Preservation - Existing Test Audio Shortcut

_For any_ keyboard input Ctrl+Shift+T (regardless of dubbing state), the fixed system SHALL produce the same test audio playback behavior as the original system, preserving the existing `testAudioPlayback()` functionality.

**Validates: Requirements 2.6, 3.1, 3.2, 3.6**

## Fix Implementation

### Changes Required

Assuming our root cause analysis is correct:

**File**: `chrome-extension/src/content/content.js`

**Function**: `startDubbing()`

**Specific Changes**:

1. **Remove Hardcoded Fallback URL**: Replace fallback logic to use test mode instead
   ```javascript
   // BEFORE:
   const backendUrl = backend || 'wss://unshaven-awaken-preacher.ngrok-free.dev/ws';
   
   // AFTER:
   // No fallback URL - if no enabled backends, enter test mode
   const enabledBackends = backends.filter(b => b.enabled);
   if (testMode || enabledBackends.length === 0) {
     console.log('🧪 TEST MODE: No backends available, playing demo audio');
     await this.setupAudioProcessing();
     this.isActive = true;
     this.dubbingButton.classList.add('active');
     this.updateStatus('Active (Test Mode - No Backend)', 'active');
     this.startTestMode();
     return;
   }
   ```

2. **Add Health Check Function**: New method to verify backend availability before connection
   ```javascript
   /**
    * Check if backend is alive by pinging health endpoint
    * @param {string} backendUrl - WebSocket URL (wss://...)
    * @returns {Promise<boolean>} - true if healthy, false otherwise
    */
   async checkBackendHealth(backendUrl) {
     try {
       // Convert wss:// to https:// for health check
       const healthUrl = backendUrl.replace('wss://', 'https://').replace('/ws', '/health');
       
       console.log(`🏥 Health check: ${healthUrl}`);
       
       const controller = new AbortController();
       const timeoutId = setTimeout(() => controller.abort(), 3000); // 3s timeout
       
       const response = await fetch(healthUrl, {
         method: 'GET',
         signal: controller.signal
       });
       
       clearTimeout(timeoutId);
       
       if (response.ok) {
         const data = await response.json();
         console.log('✅ Backend healthy:', data);
         return true;
       }
       
       console.warn('⚠️ Backend unhealthy:', response.status);
       return false;
       
     } catch (error) {
       console.warn('⚠️ Health check failed:', error.message);
       return false;
     }
   }
   ```

3. **Integrate Health Check in startDubbing**: Call health check before attempting connection
   ```javascript
   // After getting enabled backends:
   const enabledBackends = backends.filter(b => b.enabled).sort((a, b) => a.priority - b.priority);
   
   // Try each backend in priority order
   let healthyBackend = null;
   for (const backend of enabledBackends) {
     const isHealthy = await this.checkBackendHealth(backend.url);
     if (isHealthy) {
       healthyBackend = backend;
       break;
     }
   }
   
   if (!healthyBackend) {
     throw new Error('All backends are offline. Check URLs in settings or enable Test Mode (Ctrl+Shift+T)');
   }
   
   const backendUrl = healthyBackend.url;
   console.log(`📡 Using backend: ${backendUrl}`);
   ```

4. **Refactor Test Mode Logic**: Extract test mode interval logic to separate method
   ```javascript
   /**
    * Start test mode - play demo audio on interval
    */
   startTestMode() {
     // Play initial demo audio immediately
     this.playDemoAudio();
     
     // Play demo audio every 3 seconds
     this.testModeInterval = setInterval(() => {
       this.playDemoAudio();
     }, 3000);
   }
   ```

5. **Improve Error Messages**: Update catch block to provide actionable guidance
   ```javascript
   catch (error) {
     console.error('❌ Failed to start dubbing:', error);
     
     // Provide user-friendly error message
     let errorMessage = error.message;
     if (errorMessage.includes('offline') || errorMessage.includes('timeout') || errorMessage.includes('connection')) {
       errorMessage = 'Backend is offline. Check URL in settings or enable Test Mode';
     }
     
     this.updateStatus(errorMessage, 'error');
     
     // Auto-hide after 5 seconds
     setTimeout(() => this.updateStatus('', 'idle'), 5000);
   }
   ```

6. **Update Demo Audio Generator**: Make test audio more speech-like (optional enhancement)
   ```javascript
   async playDemoAudio() {
     console.log('🎵 Playing demo audio...');
     
     const sampleRate = 16000;
     const duration = 1.5; // 1.5 seconds
     const numSamples = sampleRate * duration;
     
     const audioBuffer = this.audioContext.createBuffer(1, numSamples, sampleRate);
     const channelData = audioBuffer.getChannelData(0);
     
     // Generate speech-like audio (formant synthesis)
     // F1=700Hz (vowel 'ah'), F2=1220Hz (vowel 'ah'), with amplitude envelope
     for (let i = 0; i < numSamples; i++) {
       const t = i / sampleRate;
       const envelope = Math.exp(-3 * t); // Decay envelope
       const f1 = 0.4 * Math.sin(2 * Math.PI * 700 * t);
       const f2 = 0.3 * Math.sin(2 * Math.PI * 1220 * t);
       const f3 = 0.2 * Math.sin(2 * Math.PI * 2600 * t);
       channelData[i] = envelope * (f1 + f2 + f3);
     }
     
     // Add to queue
     this.audioQueue.push({
       buffer: audioBuffer,
       chunkId: this.chunkId++,
       timestamp: Date.now(),
       processingTime: 100
     });
     
     console.log('✅ Demo audio added to queue');
     
     // Show demo translation
     this.showTranslation(
       'This is test mode audio', 
       'මෙය පරීක්ෂණ ප්‍රකාරයේ ශ්‍රව්‍ය වේ'
     );
   }
   ```

**File**: `chrome-extension/src/options/options.html`

**Changes**: Add Test Mode toggle to settings UI

7. **Add Test Mode Section**: Insert after Performance section
   ```html
   <div class="section">
     <h2>Test Mode</h2>
     <p>Test mode plays demo audio without connecting to backend. Use this to verify audio playback works.</p>
     <label>
       <input type="checkbox" id="test-mode">
       Enable Test Mode (bypass backend connection)
     </label>
     <br>
     <p class="help-text">
       💡 Tip: You can also press <kbd>Ctrl+Shift+T</kbd> while watching videos to test audio playback.
     </p>
   </div>
   ```

**File**: `chrome-extension/src/options/options.js`

**Changes**: Load and save test mode setting

8. **Load Test Mode Setting**: Update `loadSettings()`
   ```javascript
   const result = await chrome.storage.sync.get([
     'backends',
     'vocalVolume',
     'musicVolume',
     'autoReconnect',
     'showTranslation',
     'testMode' // ADD THIS
   ]);
   
   // ... existing code ...
   
   document.getElementById('test-mode').checked = result.testMode || false; // ADD THIS
   ```

9. **Save Test Mode Setting**: Update `saveSettings()`
   ```javascript
   const settings = {
     backends: backends,
     vocalVolume: parseInt(document.getElementById('vocal-volume').value) / 100,
     musicVolume: parseInt(document.getElementById('music-volume').value) / 100,
     autoReconnect: document.getElementById('auto-reconnect').checked,
     showTranslation: document.getElementById('show-translation').checked,
     testMode: document.getElementById('test-mode').checked // ADD THIS
   };
   ```

10. **Update Backend Test Function**: Update `testBackend()` to use health check
    ```javascript
    async function testBackend(index) {
      const backend = backends[index];
      showStatus(`Testing ${backend.name}...`, 'success');
      
      try {
        // Convert wss:// to https:// for health check
        const healthUrl = backend.url.replace('wss://', 'https://').replace('/ws', '/health');
        
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 5000);
        
        const startTime = Date.now();
        const response = await fetch(healthUrl, {
          method: 'GET',
          signal: controller.signal
        });
        const latency = Date.now() - startTime;
        
        clearTimeout(timeoutId);
        
        if (response.ok) {
          const data = await response.json();
          showStatus(
            `✅ ${backend.name}: Connected! Latency: ${latency}ms, ` +
            `Status: ${data.status || 'healthy'}`,
            'success'
          );
        } else {
          showStatus(`❌ ${backend.name}: HTTP ${response.status}`, 'error');
        }
      } catch (error) {
        if (error.name === 'AbortError') {
          showStatus(`❌ ${backend.name}: Timeout (>5s)`, 'error');
        } else {
          showStatus(`❌ ${backend.name}: ${error.message}`, 'error');
        }
      }
    }
    ```

## Testing Strategy

### Validation Approach

The testing strategy follows a two-phase approach: first, surface counterexamples that demonstrate the bug on unfixed code, then verify the fix works correctly and preserves existing behavior.

### Exploratory Bug Condition Checking

**Goal**: Surface counterexamples that demonstrate the bug BEFORE implementing the fix. Confirm or refute the root cause analysis. If we refute, we will need to re-hypothesize.

**Test Plan**: Observe the unfixed code behavior when:
1. Backends array is empty in Chrome storage
2. Backend URL is expired/unreachable
3. User attempts to start dubbing

Run these tests on the UNFIXED code to observe failures and understand the root cause.

**Test Cases**:

1. **Empty Backends Array Test** (will fail on unfixed code)
   - Clear Chrome storage backends array
   - Click dubbing button
   - **Expected on unfixed**: Falls back to hardcoded URL, times out after 10s, shows "WebSocket connection timeout"
   - **Confirms hypothesis**: Hardcoded fallback URL causes guaranteed failure

2. **Expired ngrok URL Test** (will fail on unfixed code)
   - Set backend URL to `wss://expired-tunnel.ngrok-free.dev/ws`
   - Click dubbing button
   - **Expected on unfixed**: Attempts connection without health check, times out after 10s
   - **Confirms hypothesis**: No pre-connection health check wastes time

3. **No Test Mode Toggle Test** (will fail on unfixed code)
   - Open options page
   - Look for test mode checkbox
   - **Expected on unfixed**: No test mode toggle exists in UI
   - **Confirms hypothesis**: Users cannot enable test mode from settings

4. **Cryptic Error Message Test** (will fail on unfixed code)
   - Trigger connection timeout
   - Observe error message
   - **Expected on unfixed**: Shows "WebSocket connection timeout" without actionable guidance
   - **Confirms hypothesis**: Error messages are not user-friendly

**Expected Counterexamples**:
- 10-second timeout delay before error is shown
- Error message provides no actionable next steps
- No automatic fallback to test mode when backends are unavailable
- No way to enable test mode from settings UI

### Fix Checking

**Goal**: Verify that for all inputs where the bug condition holds, the fixed function produces the expected behavior.

**Pseudocode:**
```
FOR ALL startDubbingRequest WHERE isBugCondition(startDubbingRequest) DO
  result := startDubbing_fixed(startDubbingRequest)
  
  IF request.backends.isEmpty() OR request.allBackendsUnreachable() THEN
    ASSERT result.enteredTestMode == true
    ASSERT result.playingDemoAudio == true
    ASSERT result.statusMessage CONTAINS "Test Mode"
    ASSERT result.websocketAttempted == false
  END IF
  
  IF request.backends.allUnreachable() AND NOT request.testMode THEN
    ASSERT result.healthCheckPerformed == true
    ASSERT result.errorMessage CONTAINS "offline"
    ASSERT result.errorMessage CONTAINS "settings"
    ASSERT result.errorMessage CONTAINS "Test Mode"
  END IF
END FOR
```

**Test Cases After Fix**:

1. **Empty Backends → Test Mode**
   - Clear backends array
   - Click dubbing button
   - **Assert**: Enters test mode immediately (no timeout)
   - **Assert**: Status shows "Active (Test Mode - No Backend)"
   - **Assert**: Demo audio plays every 3 seconds
   - **Assert**: No WebSocket connection attempted

2. **Unreachable Backend → Health Check Fails**
   - Set backend to `wss://fake-backend.ngrok-free.dev/ws`
   - Click dubbing button
   - **Assert**: Health check performed within 3 seconds
   - **Assert**: Error message is "All backends are offline. Check URLs in settings or enable Test Mode (Ctrl+Shift+T)"
   - **Assert**: No WebSocket connection attempted

3. **Test Mode Enabled → Skip Backend**
   - Enable test mode in settings
   - Add valid backend URL
   - Click dubbing button
   - **Assert**: Test mode takes precedence, skips backend
   - **Assert**: Demo audio plays

4. **Ctrl+Shift+T Shortcut → Immediate Test Audio**
   - Press Ctrl+Shift+T
   - **Assert**: Test audio plays immediately
   - **Assert**: Audio queue receives test buffer
   - **Assert**: Works regardless of dubbing state

### Preservation Checking

**Goal**: Verify that for all inputs where the bug condition does NOT hold, the fixed function produces the same result as the original function.

**Pseudocode:**
```
FOR ALL startDubbingRequest WHERE NOT isBugCondition(startDubbingRequest) DO
  // Request with valid, reachable backend
  
  originalResult := startDubbing_original(startDubbingRequest)
  fixedResult := startDubbing_fixed(startDubbingRequest)
  
  ASSERT fixedResult.websocketConnected == originalResult.websocketConnected
  ASSERT fixedResult.audioProcessingSetup == originalResult.audioProcessingSetup
  ASSERT fixedResult.mediaStreamCaptured == originalResult.mediaStreamCaptured
  ASSERT fixedResult.audioQueueStarted == originalResult.audioQueueStarted
  ASSERT fixedResult.statusMessage == originalResult.statusMessage
END FOR
```

**Testing Approach**: Property-based testing is recommended for preservation checking because:
- It generates many test cases automatically across the input domain
- It catches edge cases that manual unit tests might miss
- It provides strong guarantees that behavior is unchanged for all non-buggy inputs

**Test Plan**: Observe behavior on UNFIXED code first with valid backend, then write property-based tests capturing that behavior.

**Test Cases**:

1. **Valid Backend Preservation** (observe unfixed first)
   - Set up a working ngrok tunnel with valid backend
   - Click dubbing button on unfixed code
   - **Observe**: WebSocket connects, audio chunks sent, dubbed audio received
   - **Write test**: Verify fixed code produces identical behavior
   - **Assert**: Health check passes, WebSocket connects, audio processing identical

2. **Audio Queue Processing Preservation** (observe unfixed first)
   - While dubbing with valid backend on unfixed code
   - **Observe**: Audio buffers added to queue, played sequentially without overlap
   - **Write test**: Verify fixed code processes queue identically
   - **Assert**: playAudioBuffer behavior unchanged, queue FIFO order preserved

3. **Video Sync Preservation** (observe unfixed first)
   - While dubbing with valid backend on unfixed code
   - Seek video or pause/resume
   - **Observe**: Audio queue clears on time jumps >0.5s
   - **Write test**: Verify fixed code handles video sync identically
   - **Assert**: videoSync logic unchanged, drift detection threshold same

4. **Volume Control Preservation** (observe unfixed first)
   - While dubbing with valid backend on unfixed code
   - Adjust volume via adjustVolume method
   - **Observe**: outputGainNode.gain.value changes, volume indicator updates
   - **Write test**: Verify fixed code handles volume identically
   - **Assert**: Volume adjustment logic unchanged

5. **Keyboard Shortcut Preservation** (observe unfixed first)
   - Press Ctrl+Shift+T on unfixed code
   - **Observe**: testAudioPlayback runs, test tone plays through audio context
   - **Write test**: Verify fixed code handles Ctrl+Shift+T identically
   - **Assert**: Test tone generation unchanged, queue processing identical

### Unit Tests

- Test `checkBackendHealth()` with various URLs (valid, invalid, timeout, network error)
- Test `startDubbing()` with empty backends array → enters test mode
- Test `startDubbing()` with unreachable backend → health check fails, shows error
- Test `startDubbing()` with valid backend → health check passes, connects WebSocket
- Test `startTestMode()` sets up interval and plays demo audio
- Test `playDemoAudio()` generates audio buffer and adds to queue
- Test error message formatting for various failure modes
- Test that Ctrl+Shift+T keyboard shortcut calls `testAudioPlayback()`

### Property-Based Tests

- Generate random backend configurations (enabled/disabled, various priorities) and verify:
  - Empty or all-disabled backends trigger test mode
  - Backends are tried in priority order
  - First healthy backend is selected
- Generate random health check responses (200 OK, 404, 500, timeout) and verify correct handling
- Generate random audio queue states and verify preservation of queue processing behavior
- Generate random video time jumps and verify preservation of sync logic

### Integration Tests

- **Full Flow with Valid Backend**: Start dubbing → health check passes → WebSocket connects → audio chunks sent → dubbed audio received → queue processes audio
- **Full Flow with Empty Backends**: Start dubbing → test mode activates → demo audio plays every 3s → translation overlay shows test messages
- **Full Flow with Unreachable Backend**: Start dubbing → health check fails → error message shows → user opens settings → adds valid backend → tries again → succeeds
- **Settings UI Integration**: Open options page → enable test mode → save settings → close options → click dubbing button → test mode activates
- **Keyboard Shortcut Integration**: Watch video → press Ctrl+Shift+T → test audio plays immediately → works while dubbing is active or inactive
- **Backend Failover**: Configure 3 backends (priority 1, 2, 3) → first is offline → health check tries priority 2 → succeeds → connects to priority 2 backend
