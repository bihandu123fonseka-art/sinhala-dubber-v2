/**
 * Sinhala Dubber - Content Script
 * Runs on YouTube pages, captures audio, and manages dubbing
 */

console.log('🎬 Sinhala Dubber content script loaded');

class SinhalaDubber {
  constructor() {
    this._initState();
    this.init();
  }
  
  _initState() {
    this.isActive = false;
    this.audioContext = null;
    this.mediaStream = null;
    this.audioWorklet = null;
    this.websocket = null;
    this.chunkId = 0;
    
    // Audio playback queue for synchronization
    this.audioQueue = [];
    this.isPlaying = false;
    this.isQueueRunning = false;
    this.outputGainNode = null;
    this.vocalVolume = 1.0;
    this.musicVolume = 0.3;
    
    // Video synchronization
    this.videoSync = {
      offset: 0, // Time offset between video and dubbed audio
      lastVideoTime: 0,
      driftThreshold: 0.5 // seconds
    };
    
    // UI elements
    this.dubbingButton = null;
    this.statusIndicator = null;
    
    // Test mode
    this.testModeInterval = null;
    
    // Translation overlay
    this.translationTimeout = null;
    
    // Performance metrics
    this.metrics = {
      latency: 0,
      chunksProcessed: 0,
      errors: 0,
      startTime: null
    };
    
    // Pre-Dub ("Dub First") state: record full video, batch-dub via HTTP
    this.preDub = {
      active: false,
      chunks: [],
      startVideoTime: 0,
      jobId: null
    };
  }
  
  async init() {
    console.log('🔧 Initializing Sinhala Dubber...');
    
    // Wait for YouTube player
    await this.waitForYouTubePlayer();
    
    // Create UI
    this.createUI();
    
    // Listen for messages from background
    chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
      this.handleMessage(message, sendResponse);
      return true; // Keep channel open
    });
    
    // Listen for keyboard shortcuts (for testing)
    document.addEventListener('keydown', (e) => {
      // Ctrl+Shift+T = Test audio playback
      if (e.ctrlKey && e.shiftKey && e.key === 'T') {
        e.preventDefault();
        this.testAudioPlayback();
      }
    });
    
    console.log('✅ Initialization complete');
  }
  
  /**
   * Test audio playback directly (bypass WebSocket)
   */
  async testAudioPlayback() {
    console.log('🧪 Testing audio playback...');
    
    if (!this.audioContext) {
      this.audioContext = new (window.AudioContext || window.webkitAudioContext)({
        sampleRate: 16000,
        latencyHint: 'interactive'
      });
      
      this.outputGainNode = this.audioContext.createGain();
      this.outputGainNode.gain.value = 1.0;
      this.outputGainNode.connect(this.audioContext.destination);
    }

    // Start queue processor if not already running
    this.startAudioQueueProcessor();
    
    // Generate test tone
    const sampleRate = 16000;
    const duration = 1.0;
    const numSamples = sampleRate * duration;
    
    const audioBuffer = this.audioContext.createBuffer(1, numSamples, sampleRate);
    const channelData = audioBuffer.getChannelData(0);
    
    // 440Hz + 554Hz harmony
    for (let i = 0; i < numSamples; i++) {
      const t = i / sampleRate;
      channelData[i] = 0.5 * Math.sin(2 * Math.PI * 440 * t) + 
                       0.3 * Math.sin(2 * Math.PI * 554 * t);
    }
    
    // Add to queue
    this.audioQueue.push({
      buffer: audioBuffer,
      chunkId: 999,
      timestamp: Date.now(),
      processingTime: 0
    });
    
    console.log('✅ Test audio added to queue, should play now');
    this.updateStatus('🔊 Playing test audio...', 'active');
    
    setTimeout(() => {
      if (!this.isActive) {
        this.updateStatus('', 'idle');
        this.isQueueRunning = false;
      }
    }, 3000);
  }
  
  async waitForYouTubePlayer() {
    return new Promise((resolve) => {
      const checkPlayer = () => {
        const player = document.querySelector('video');
        if (player) {
          console.log('✅ YouTube player found');
          this.videoElement = player;
          resolve();
        } else {
          setTimeout(checkPlayer, 500);
        }
      };
      checkPlayer();
    });
  }
  
  createUI() {
    // Create dubbing button
    const buttonContainer = document.createElement('div');
    buttonContainer.id = 'sinhala-dubber-button';
    buttonContainer.className = 'ytp-button';
    buttonContainer.innerHTML = `
      <button class="ytp-button" id="dubbing-toggle" title="Toggle Sinhala Dubbing (Ctrl+Shift+D)">
        <svg width="100%" height="100%" viewBox="0 0 24 24" fill="currentColor">
          <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8zm-2-3.5l6-3.5-6-3.5v7z"/>
        </svg>
      </button>
    `;
    
    // Insert button into YouTube controls
    const controls = document.querySelector('.ytp-right-controls');
    if (controls) {
      controls.insertBefore(buttonContainer, controls.firstChild);
      
      this.dubbingButton = buttonContainer.querySelector('#dubbing-toggle');
      this.dubbingButton.addEventListener('click', () => this.toggleDubbing());
    }
    
    // Create status indicator
    const statusDiv = document.createElement('div');
    statusDiv.id = 'sinhala-dubber-status';
    statusDiv.style.display = 'none';
    statusDiv.innerHTML = `
      <div class="dubber-status-content">
        <span class="dubber-status-icon">🎙️</span>
        <span class="dubber-status-text">Initializing...</span>
        <span class="dubber-status-latency"></span>
      </div>
    `;
    document.body.appendChild(statusDiv);
    this.statusIndicator = statusDiv;
    
    console.log('✅ UI created');
  }
  
  async toggleDubbing() {
    if (this.isActive) {
      await this.stopDubbing();
    } else {
      await this.startDubbing();
    }
  }
  
  async startDubbing() {
    console.log('🎙️ Starting dubbing...');
    
    try {
      // Show status
      this.updateStatus('Connecting...', 'initializing');
      
      // Get backends from storage
      const result = await chrome.storage.sync.get(['backends', 'testMode']);
      const backends = result.backends || [];
      const testMode = result.testMode || false;
      
      // Filter to enabled backends only
      const enabledBackends = backends.filter(b => b.enabled);
      
      // TEST MODE: Skip WebSocket and play demo audio
      if (testMode || enabledBackends.length === 0) {
        console.log('🧪 TEST MODE: No backends available, playing demo audio');
        await this.setupAudioProcessing();
        this.isActive = true;
        this.dubbingButton.classList.add('active');
        this.updateStatus('Active (Test Mode - No Backend)', 'active');
        
        this.startTestMode();
        
        return;
      }
      
      // Request background to start tab capture
      const response = await chrome.runtime.sendMessage({
        type: 'START_DUBBING',
        data: { url: window.location.href }
      });
      
      if (!response.success) {
        throw new Error(response.error);
      }
      
      const { streamId } = response.data;
      
      // Sort backends by priority and find the first healthy one
      const sortedBackends = enabledBackends.sort((a, b) => a.priority - b.priority);
      
      let healthyBackend = null;
      for (const backend of sortedBackends) {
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
      
      // Get media stream from streamId
      this.mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          mandatory: {
            chromeMediaSource: 'tab',
            chromeMediaSourceId: streamId
          }
        }
      });
      
      console.log('✅ Media stream obtained');
      
      // Create audio context and processing
      await this.setupAudioProcessing();
      
      // Connect to WebSocket backend
      await this.connectWebSocket(backendUrl);
      
      // Update UI
      this.isActive = true;
      this.dubbingButton.classList.add('active');
      this.updateStatus('Active', 'active');
      
      console.log('✅ Dubbing started');
      
    } catch (error) {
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
  }
  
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
  
  /**
   * Play demo Sinhala audio for testing
   */
  async playDemoAudio() {
    console.log('🎵 Playing demo audio...');
    
    const sampleRate = 16000;
    const duration = 1.5; // 1.5 seconds
    const numSamples = sampleRate * duration;
    
    const audioBuffer = this.audioContext.createBuffer(1, numSamples, sampleRate);
    const channelData = audioBuffer.getChannelData(0);
    
    // Generate speech-like audio (formant synthesis)
    // F1=700Hz (vowel 'ah'), F2=1220Hz (vowel 'ah'), F3=2600Hz with amplitude envelope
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
  
  async stopDubbing() {
    console.log('🛑 Stopping dubbing...');
    
    try {
      // Stop queue processor
      this.isQueueRunning = false;
      this.audioQueue = [];
      
      // Stop test mode interval
      if (this.testModeInterval) {
        clearInterval(this.testModeInterval);
        this.testModeInterval = null;
      }
      
      // Close WebSocket
      if (this.websocket) {
        this.websocket.close();
        this.websocket = null;
      }
      
      // Stop audio processing
      if (this.audioContext) {
        await this.audioContext.close();
        this.audioContext = null;
      }
      
      // Stop media stream
      if (this.mediaStream) {
        this.mediaStream.getTracks().forEach(track => track.stop());
        this.mediaStream = null;
      }
      
      // Notify background
      await chrome.runtime.sendMessage({ type: 'STOP_DUBBING' });
      
      // Update UI
      this.isActive = false;
      this.dubbingButton.classList.remove('active');
      this.updateStatus('', 'idle');
      
      console.log('✅ Dubbing stopped');
      
    } catch (error) {
      console.error('❌ Error stopping dubbing:', error);
    }
  }
  
  /**
   * Pre-Dub ("Dub First") mode
   * Record the whole video, batch-dub it on the server, then play back
   * the dubbed audio in sync. Zero live latency, best translation quality.
   */
  async togglePreDub() {
    if (this.preDub.active) {
      await this.stopPreDub();
    } else {
      await this.startPreDub();
    }
  }
  
  async startPreDub() {
    console.log('🎬 Starting Pre-Dub recording...');
    
    try {
      if (this.isActive) {
        throw new Error('Live dubbing is active. Stop it first.');
      }
      
      this.updateStatus('Pre-Dub: Recording video audio...', 'initializing');
      
      const result = await chrome.storage.sync.get(['backends']);
      const backends = (result.backends || []).filter(b => b.enabled);
      if (backends.length === 0) {
        throw new Error('No backends configured. Check settings.');
      }
      
      // Request tab capture (same as live dubbing)
      const response = await chrome.runtime.sendMessage({
        type: 'START_DUBBING',
        data: { url: window.location.href }
      });
      
      if (!response.success) {
        throw new Error(response.error);
      }
      
      const { streamId } = response.data;
      
      this.mediaStream = await navigator.mediaDevices.getUserMedia({
        audio: {
          mandatory: {
            chromeMediaSource: 'tab',
            chromeMediaSourceId: streamId
          }
        }
      });
      
      await this.setupAudioProcessing();
      
      this.preDub.active = true;
      this.preDub.chunks = [];
      this.preDub.jobId = null;
      this.preDub.startVideoTime = this.videoElement ? this.videoElement.currentTime : 0;
      
      this.updateStatus('Pre-Dub: Recording... Click again to process', 'active');
      
    } catch (error) {
      console.error('❌ Failed to start Pre-Dub:', error);
      this.updateStatus(`Pre-Dub error: ${error.message}`, 'error');
      setTimeout(() => this.updateStatus('', 'idle'), 5000);
    }
  }
  
  async stopPreDub() {
    console.log('📤 Stopping Pre-Dub recording, uploading...');
    
    if (!this.preDub.active) return;
    this.preDub.active = false;
    
    try {
      // Stop capture but keep the audio context for playback
      if (this.mediaStream) {
        this.mediaStream.getTracks().forEach(track => track.stop());
        this.mediaStream = null;
      }
      
      const sampleRate = this.audioContext ? this.audioContext.sampleRate : 16000;
      
      // Concatenate recorded chunks
      const totalSamples = this.preDub.chunks.reduce((sum, c) => sum + c.length, 0);
      if (totalSamples < sampleRate) {
        this.updateStatus('Pre-Dub: Too little audio recorded', 'error');
        return;
      }
      
      const rawAudio = new Float32Array(totalSamples);
      let offset = 0;
      for (const chunk of this.preDub.chunks) {
        rawAudio.set(chunk, offset);
        offset += chunk.length;
      }
      this.preDub.chunks = [];
      
      const wavBlob = this.encodeWavBlob(rawAudio, sampleRate);
      const recordedSeconds = totalSamples / sampleRate;
      
      // Find a healthy backend
      const result = await chrome.storage.sync.get(['backends']);
      const backends = (result.backends || []).filter(b => b.enabled)
        .sort((a, b) => a.priority - b.priority);
      
      let healthyBackend = null;
      for (const backend of backends) {
        if (await this.checkBackendHealth(backend.url)) {
          healthyBackend = backend;
          break;
        }
      }
      
      if (!healthyBackend) {
        throw new Error('All backends are offline. Check settings.');
      }
      
      const httpUrl = this.wsToHttpUrl(healthyBackend.url);
      this.updateStatus(`Pre-Dub: Uploading ${recordedSeconds.toFixed(0)}s...`, 'initializing');
      
      // Upload as multipart/form-data (FastAPI File(...))
      const formData = new FormData();
      formData.append('audio', wavBlob, 'recording.wav');
      
      const uploadRes = await fetch(`${httpUrl}/dub`, {
        method: 'POST',
        body: formData
      });
      
      if (!uploadRes.ok) {
        throw new Error(`Upload failed (${uploadRes.status})`);
      }
      
      const { job_id } = await uploadRes.json();
      if (!job_id) {
        throw new Error('Server rejected the job');
      }
      
      this.preDub.jobId = job_id;
      
      // Poll until done
      let wavResponse = null;
      for (let attempt = 0; attempt < 6000; attempt++) { // up to ~2 hours at 1.2s
        const pollRes = await fetch(`${httpUrl}/dub/${job_id}`);
        
        if (pollRes.headers.get('content-type') && pollRes.headers.get('content-type').includes('audio/wav')) {
          wavResponse = pollRes;
          break;
        }
        
        const status = await pollRes.json();
        if (status.status === 'error') {
          throw new Error(`Dubbing failed: ${status.error}`);
        }
        if (status.status === 'not_found') {
          throw new Error('Job not found (server restarted?)');
        }
        
        this.updateStatus(
          `Pre-Dub: ${Math.round(status.progress * 100)}% (${recordedSeconds.toFixed(0)}s audio)...`,
          'initializing'
        );
        await new Promise(r => setTimeout(r, 1200));
      }
      
      if (!wavResponse) {
        throw new Error('Pre-Dub timed out');
      }
      
      const wavBytes = new Uint8Array(await wavResponse.arrayBuffer());
      const audioBuffer = await this.decodeWavBytesToBuffer(wavBytes);
      
      // Queue the dubbed track; seek video to the recording start so
      // playback aligns with the dubbed audio.
      if (this.videoElement && this.preDub.startVideoTime > 0) {
        this.videoElement.currentTime = this.preDub.startVideoTime;
      }
      
      this.audioQueue = [];
      this.audioQueue.push({
        buffer: audioBuffer,
        chunkId: 900000,
        timestamp: Date.now(),
        processingTime: 0
      });
      
      this.metrics.chunksProcessed++;
      this.updateStatus(
        `Pre-Dub: Ready (${audioBuffer.duration.toFixed(0)}s) • Press play`,
        'active'
      );
      
      setTimeout(() => {
        if (!this.preDub.active) {
          this.updateStatus('', 'idle');
        }
      }, 8000);
      
    } catch (error) {
      console.error('❌ Pre-Dub failed:', error);
      this.updateStatus(`Pre-Dub error: ${error.message}`, 'error');
      setTimeout(() => this.updateStatus('', 'idle'), 6000);
    }
  }
  
  encodeWavBlob(float32Audio, sampleRate) {
    const numSamples = float32Audio.length;
    const buffer = new ArrayBuffer(44 + numSamples * 2);
    const view = new DataView(buffer);
    
    // RIFF header
    const writeStr = (offset, str) => {
      for (let i = 0; i < str.length; i++) {
        view.setUint8(offset + i, str.charCodeAt(i));
      }
    };
    
    writeStr(0, 'RIFF');
    view.setUint32(4, 36 + numSamples * 2, true);
    writeStr(8, 'WAVE');
    writeStr(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); // PCM
    view.setUint16(22, 1, true); // mono
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true); // byte rate
    view.setUint16(32, 2, true); // block align
    view.setUint16(34, 16, true); // bits per sample
    writeStr(36, 'data');
    view.setUint32(40, numSamples * 2, true);
    
    for (let i = 0; i < numSamples; i++) {
      const s = Math.max(-1, Math.min(1, float32Audio[i]));
      view.setInt16(44 + i * 2, s * 32767, true);
    }
    
    return new Blob([buffer], { type: 'audio/wav' });
  }
  
  wsToHttpUrl(wsUrl) {
    return wsUrl
      .replace('wss://', 'https://')
      .replace('ws://', 'http://')
      .replace(/\/ws\/?$/, '');
  }
  
  async decodeWavBytesToBuffer(bytes) {
    try {
      return await this.audioContext.decodeAudioData(
        bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)
      );
    } catch (decodeError) {
      // Manual decode as 16-bit PCM (skip WAV header)
      let audioStart = 0;
      if (bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46) {
        audioStart = 44;
      }
      
      const pcmData = new Int16Array(
        bytes.buffer,
        bytes.byteOffset + audioStart,
        (bytes.byteLength - audioStart) / 2
      );
      
      const float32Array = new Float32Array(pcmData.length);
      for (let i = 0; i < pcmData.length; i++) {
        float32Array[i] = pcmData[i] / 32768.0;
      }
      
      const audioBuffer = this.audioContext.createBuffer(1, float32Array.length, 16000);
      audioBuffer.copyToChannel(float32Array, 0);
      return audioBuffer;
    }
  }
  
  async setupAudioProcessing() {
    // Create audio context
    this.audioContext = new (window.AudioContext || window.webkitAudioContext)({
      sampleRate: 16000, // 16kHz for Whisper
      latencyHint: 'interactive'
    });
    
    // Create output gain node for volume control
    this.outputGainNode = this.audioContext.createGain();
    this.outputGainNode.gain.value = this.vocalVolume;
    this.outputGainNode.connect(this.audioContext.destination);
    
    console.log('✅ Audio context and output created');
    
    // Only setup media stream processing if we have a media stream
    if (this.mediaStream) {
      // Create source from media stream
      const source = this.audioContext.createMediaStreamSource(this.mediaStream);
      
      // Create script processor for audio chunks
      const bufferSize = 4096;
      this.processor = this.audioContext.createScriptProcessor(bufferSize, 1, 1);
      
      this.processor.onaudioprocess = (event) => {
        const inputData = event.inputBuffer.getChannelData(0);
        
        // Pre-Dub recording: buffer raw float32 audio
        if (this.preDub.active) {
          this.preDub.chunks.push(new Float32Array(inputData));
        }
        
        // Live dubbing: stream to WebSocket
        if (this.websocket && this.websocket.readyState === WebSocket.OPEN) {
          this.sendAudioChunk(inputData);
        }
      };
      
      // Connect nodes
      source.connect(this.processor);
      this.processor.connect(this.audioContext.destination);
      
      console.log('✅ Media stream processing setup');
    }
    
    // Start audio queue processor
    this.startAudioQueueProcessor();
    
    // Monitor video playback for sync
    if (this.videoElement) {
      this.startVideoSyncMonitor();
    }
    
    console.log('✅ Audio processing setup complete');
  }
  
  async connectWebSocket(backendUrl) {
    return new Promise((resolve, reject) => {
      console.log(`📡 Connecting to ${backendUrl}`);
      
      // Create WebSocket connection
      this.websocket = new WebSocket(backendUrl);
      
      this.websocket.onopen = () => {
        console.log('✅ WebSocket connected');
        this.updateStatus('Connected', 'active');
        resolve();
      };
      
      this.websocket.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          this.handleWebSocketMessage(message);
        } catch (error) {
          console.error('Failed to parse message:', error);
        }
      };
      
      this.websocket.onerror = (error) => {
        console.error('❌ WebSocket error:', error);
        this.updateStatus('Connection error', 'error');
        reject(new Error('WebSocket connection failed'));
      };
      
      this.websocket.onclose = (event) => {
        console.log('🔌 WebSocket closed:', event.code);
        
        if (this.isActive) {
          this.updateStatus('Disconnected', 'error');
          
          // Auto-reconnect after 3 seconds
          if (event.code !== 1000) { // Not normal closure
            setTimeout(() => {
              if (this.isActive) {
                console.log('🔄 Attempting to reconnect...');
                this.connectWebSocket(backendUrl).catch(err => {
                  console.error('Reconnection failed:', err);
                });
              }
            }, 3000);
          }
        }
      };
      
      // Connection timeout
      setTimeout(() => {
        if (this.websocket.readyState !== WebSocket.OPEN) {
          this.websocket.close();
          reject(new Error('WebSocket connection timeout'));
        }
      }, 10000);
    });
  }
  
  sendAudioChunk(audioData) {
    // Convert Float32Array to base64
    const int16Array = new Int16Array(audioData.length);
    for (let i = 0; i < audioData.length; i++) {
      int16Array[i] = Math.max(-32768, Math.min(32767, audioData[i] * 32768));
    }
    
    const base64 = btoa(String.fromCharCode(...new Uint8Array(int16Array.buffer)));
    
    // Send to backend
    const message = {
      type: 'audio_chunk',
      chunk_id: this.chunkId++,
      audio_data: base64,
      sample_rate: this.audioContext.sampleRate,
      timestamp: Date.now()
    };
    
    this.websocket.send(JSON.stringify(message));
  }
  
  handleWebSocketMessage(message) {
    switch (message.type) {
      case 'connection_established':
        console.log('✅ Connection established:', message.connection_id);
        break;
      
      case 'dubbed_audio':
        this.playDubbedAudio(message);
        break;
      
      case 'status_update':
        console.log('📊 Status:', message);
        break;
      
      case 'error':
        console.error('❌ Backend error:', message.message);
        this.updateStatus(`Error: ${message.message}`, 'error');
        break;
    }
  }
  
  async playDubbedAudio(message) {
    try {
      console.log('🎵 Decoding audio...');
      
      // Decode base64 to ArrayBuffer
      const binaryString = atob(message.audio_data);
      const bytes = new Uint8Array(binaryString.length);
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i);
      }
      
      console.log(`📊 Audio data: ${bytes.length} bytes`);
      
      // Try to decode using Web Audio API (handles WAV/MP3 automatically)
      let audioBuffer;
      try {
        audioBuffer = await this.audioContext.decodeAudioData(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength));
        console.log('✅ Decoded with Web Audio API');
      } catch (decodeError) {
        console.log('⚠️ Web Audio decode failed, trying manual decode...');
        
        // Manual decode as 16-bit PCM
        const sampleRate = message.metadata.sample_rate || 16000;
        
        // Skip WAV header if present (first 44 bytes)
        let audioStart = 0;
        if (bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46) {
          audioStart = 44; // Skip WAV header
          console.log('📄 Detected WAV header, skipping...');
        }
        
        // Convert bytes to Int16Array (16-bit PCM)
        const pcmData = new Int16Array(
          bytes.buffer,
          bytes.byteOffset + audioStart,
          (bytes.byteLength - audioStart) / 2
        );
        
        // Convert to Float32 (-1 to 1)
        const float32Array = new Float32Array(pcmData.length);
        for (let i = 0; i < pcmData.length; i++) {
          float32Array[i] = pcmData[i] / 32768.0;
        }
        
        console.log(`🔊 PCM samples: ${float32Array.length}`);
        
        // Create audio buffer
        audioBuffer = this.audioContext.createBuffer(1, float32Array.length, sampleRate);
        audioBuffer.copyToChannel(float32Array, 0);
        console.log('✅ Manual decode successful');
      }
      
      // Add to playback queue
      this.audioQueue.push({
        buffer: audioBuffer,
        chunkId: message.chunk_id,
        timestamp: message.metadata.timestamp || Date.now(),
        processingTime: message.metadata.processing_time_ms
      });
      
      console.log(`✅ Added to queue (${this.audioQueue.length} items)`);
      
      // Update metrics
      this.metrics.chunksProcessed++;
      if (message.metadata.processing_time_ms) {
        this.metrics.latency = message.metadata.processing_time_ms;
      }
      
      // Update status
      const statusText = `Active • ${Math.round(this.metrics.latency)}ms • ${message.metadata.source_language || 'auto'}`;
      this.updateStatus(statusText, 'active');
      
      // Show translation
      if (message.metadata.translated_text) {
        this.showTranslation(message.metadata.source_text, message.metadata.translated_text);
      }
      
    } catch (error) {
      console.error('❌ Failed to play dubbed audio:', error);
      console.error('Error details:', error.message);
      this.metrics.errors++;
    }
  }
  
  /**
   * Process audio queue and play in order
   */
  startAudioQueueProcessor() {
    if (this.isQueueRunning) return; // Don't start a second loop
    this.isQueueRunning = true;

    const processQueue = () => {
      if (!this.isQueueRunning) return; // Stop when explicitly stopped

      if (this.audioQueue.length > 0 && !this.isPlaying) {
        const audioItem = this.audioQueue.shift();
        this.playAudioBuffer(audioItem);
      }

      requestAnimationFrame(processQueue);
    };

    requestAnimationFrame(processQueue);
  }
  
  /**
   * Play audio buffer with proper timing
   */
  playAudioBuffer(audioItem) {
    console.log(`🔊 Playing audio buffer (${audioItem.buffer.duration.toFixed(2)}s)`);
    
    const source = this.audioContext.createBufferSource();
    source.buffer = audioItem.buffer;
    
    // Apply volume
    source.connect(this.outputGainNode);
    
    // Calculate when to play (for sync)
    const playTime = this.audioContext.currentTime;
    
    this.isPlaying = true;
    
    source.onended = () => {
      console.log('✅ Audio playback finished');
      this.isPlaying = false;
    };
    
    source.start(playTime);
    console.log(`▶️ Audio started at ${playTime.toFixed(2)}s`);
  }
  
  /**
   * Monitor video playback for synchronization
   */
  startVideoSyncMonitor() {
    if (!this.videoElement) return;
    
    const checkSync = () => {
      if (!this.isActive) return;
      
      const currentVideoTime = this.videoElement.currentTime;
      const drift = Math.abs(currentVideoTime - this.videoSync.lastVideoTime);
      
      // Detect seeking or pausing
      if (drift > this.videoSync.driftThreshold) {
        console.log(`🔄 Video time jump detected (${drift.toFixed(2)}s), clearing audio queue`);
        this.audioQueue = [];
      }
      
      this.videoSync.lastVideoTime = currentVideoTime;
      
      // Check again in 100ms
      if (this.isActive) {
        setTimeout(checkSync, 100);
      }
    };
    
    checkSync();
  }
  
  /**
   * Show translation text overlay
   */
  showTranslation(sourceText, translatedText) {
    // Create or update translation overlay
    let overlay = document.getElementById('sinhala-dubber-translation');
    
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.id = 'sinhala-dubber-translation';
      overlay.className = 'dubber-translation-overlay';
      document.body.appendChild(overlay);
    }
    
    overlay.innerHTML = `
      <div class="translation-content">
        <div class="translation-source">${this.escapeHtml(sourceText)}</div>
        <div class="translation-arrow">→</div>
        <div class="translation-target">${this.escapeHtml(translatedText)}</div>
      </div>
    `;
    
    // Auto-hide after 3 seconds
    clearTimeout(this.translationTimeout);
    this.translationTimeout = setTimeout(() => {
      overlay.style.opacity = '0';
    }, 3000);
    
    overlay.style.opacity = '1';
  }
  
  /**
   * Escape HTML for safe display
   */
  escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }
  
  /**
   * Adjust volume
   */
  adjustVolume(delta) {
    this.vocalVolume = Math.max(0, Math.min(2, this.vocalVolume + delta));
    
    if (this.outputGainNode) {
      this.outputGainNode.gain.value = this.vocalVolume;
    }
    
    console.log(`🔊 Volume: ${Math.round(this.vocalVolume * 100)}%`);
    this.updateStatus(`Volume: ${Math.round(this.vocalVolume * 100)}%`, 'active');
    
    // Auto-hide volume indicator
    setTimeout(() => {
      if (this.isActive) {
        this.updateStatus(`Active • ${Math.round(this.metrics.latency)}ms`, 'active');
      }
    }, 2000);
  }
  
  updateStatus(text, state) {
    if (!this.statusIndicator) return;
    
    const textElement = this.statusIndicator.querySelector('.dubber-status-text');
    if (textElement) {
      textElement.textContent = text;
    }
    
    this.statusIndicator.className = `dubber-status-${state}`;
    this.statusIndicator.style.display = text ? 'block' : 'none';
  }
  
  handleMessage(message, sendResponse) {
    console.log('📨 Content script message:', message.type);
    
    switch (message.type) {
      case 'TOGGLE_DUBBING':
        this.toggleDubbing().then(() => {
          sendResponse({ success: true });
        });
        break;
      
      case 'DUBBING_STOPPED':
        this.stopDubbing().then(() => {
          sendResponse({ success: true });
        });
        break;
      
      case 'TOGGLE_PRE_DUB':
        this.togglePreDub().then(() => {
          sendResponse({
            success: true,
            data: { active: this.preDub.active, jobId: this.preDub.jobId }
          });
        });
        break;
      
      case 'GET_PRE_DUB_STATUS':
        sendResponse({
          success: true,
          data: {
            active: this.preDub.active,
            jobId: this.preDub.jobId,
            recordedSeconds: this.audioContext
              ? this.preDub.chunks.reduce((sum, c) => sum + c.length, 0) / this.audioContext.sampleRate
              : 0
          }
        });
        break;
      
      case 'ADJUST_VOLUME':
        this.adjustVolume(message.delta);
        sendResponse({ success: true });
        break;
      
      case 'GET_METRICS':
        sendResponse({
          success: true,
          data: this.metrics
        });
        break;
      
      default:
        sendResponse({ success: false, error: 'Unknown message type' });
    }
  }
}

// Initialize when DOM is ready (content script usage)
// Skip auto-init when loaded as a module (e.g. in tests)
if (typeof module === 'undefined' || !module.exports) {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      new SinhalaDubber();
    });
  } else {
    new SinhalaDubber();
  }
}

// Export for testing
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { SinhalaDubber };
}
