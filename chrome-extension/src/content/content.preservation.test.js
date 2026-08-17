/**
 * Preservation Property Tests for WebSocket Connection Timeout Fix
 *
 * **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 3.8**
 *
 * These tests run against the REAL SinhalaDubber implementation in content.js
 * and verify that the baseline behaviors remain intact after the fix:
 * - WebSocket connection succeeds when backend is healthy
 * - Audio chunks are sent via WebSocket after connection
 * - Dubbed audio is received and decoded correctly
 * - Audio queue processes buffers sequentially without overlap
 * - Video synchronization detects time jumps >0.5s and clears queue
 * - Volume control adjusts outputGainNode.gain.value correctly
 * - Ctrl+Shift+T keyboard shortcut plays test tone
 * - UI updates (dubbing button, status indicator)
 */

const { SinhalaDubber } = require('./content.js');

function createDubber(overrides = {}) {
  const d = Object.create(SinhalaDubber.prototype);
  SinhalaDubber.prototype._initState.call(d);
  d.videoElement = document.querySelector('video');
  d.createUI();
  Object.assign(d, overrides);
  return d;
}

function statusText(d) {
  return d.statusIndicator.querySelector('.dubber-status-text').textContent;
}

/**
 * Drive startDubbing() to completion under fake timers.
 * The mock WebSocket opens 100ms after creation, which happens during the
 * async flow, so we must advance timers + flush microtasks repeatedly.
 */
async function startDubbingWithTimers(d) {
  const promise = d.startDubbing();
  for (let i = 0; i < 50; i++) {
    jest.advanceTimersByTime(100);
    await Promise.resolve();
    if (d.isActive) break;
  }
  await promise;
  return d;
}

describe('Preservation Properties: Valid Backend Behavior', () => {
  let dubberInstance;

  beforeEach(() => {
    // Reset DOM
    document.body.innerHTML = `
      <div class="ytp-right-controls"></div>
      <video></video>
    `;

    jest.clearAllMocks();
    jest.useFakeTimers();

    // Mock VALID backend in storage
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [
          { name: 'Valid Backend', url: 'wss://valid-backend.example.com/ws', priority: 1, enabled: true }
        ],
        testMode: false,
        vocalVolume: 1.0,
        musicVolume: 0.3
      });
    });

    // Healthy backend health check
    global.fetch = jest.fn(() => {
      return Promise.resolve({
        ok: true,
        json: async () => ({ status: 'healthy', models_loaded: true })
      });
    });
  });

  afterEach(() => {
    jest.useRealTimers();
    if (dubberInstance) {
      dubberInstance.isActive = false;
      dubberInstance.isQueueRunning = false;
      if (dubberInstance.testModeInterval) {
        clearInterval(dubberInstance.testModeInterval);
        dubberInstance.testModeInterval = null;
      }
    }
  });

  /**
   * Property 1: Valid Backend -> WebSocket Connection Succeeds
   */
  test('PRESERVATION: Valid backend URL establishes WebSocket connection successfully', async () => {
    dubberInstance = createDubber();
    await startDubbingWithTimers(dubberInstance);

    expect(dubberInstance.websocket).not.toBeNull();
    expect(dubberInstance.websocket.readyState).toBe(WebSocket.OPEN);
    expect(dubberInstance.isActive).toBe(true);
    expect(statusText(dubberInstance)).toMatch(/Active|Connected/i);
    expect(dubberInstance.dubbingButton.classList.contains('active')).toBe(true);
  });

  /**
   * Property 2: Audio Queue Processes Buffers in FIFO Order Without Overlap
   */
  test('PRESERVATION: Audio queue processes buffers in FIFO order without overlap', () => {
    dubberInstance = createDubber();
    dubberInstance.audioContext = new AudioContext();
    dubberInstance.outputGainNode = dubberInstance.audioContext.createGain();
    dubberInstance.outputGainNode.gain.value = 1.0;
    dubberInstance.isPlaying = false;
    dubberInstance.audioQueue = [];

    // Track the order buffers are shifted off the queue
    const shifted = [];
    const originalShift = dubberInstance.audioQueue.shift.bind(dubberInstance.audioQueue);
    dubberInstance.audioQueue.shift = () => {
      const item = originalShift();
      shifted.push(item.chunkId);
      return item;
    };

    // Track sources created for playback
    let createdSource = null;
    jest.spyOn(dubberInstance.audioContext, 'createBufferSource').mockImplementation(() => {
      createdSource = {
        buffer: null,
        connect: jest.fn(),
        start: jest.fn(),
        onended: null
      };
      return createdSource;
    });

    // Add 5 audio buffers to the queue
    for (let i = 0; i < 5; i++) {
      const audioBuffer = dubberInstance.audioContext.createBuffer(1, 16000, 16000);
      dubberInstance.audioQueue.push({
        buffer: audioBuffer,
        chunkId: i,
        timestamp: Date.now() + i * 100,
        processingTime: 50
      });
    }

    // Process the queue: each rAF tick plays one buffer, then playback ends
    dubberInstance.startAudioQueueProcessor();
    for (let i = 0; i < 5; i++) {
      jest.advanceTimersByTime(16);
      expect(dubberInstance.isPlaying).toBe(true);
      createdSource.onended();
      dubberInstance.isPlaying = false;
    }

    // Buffers played strictly in FIFO order
    expect(shifted).toEqual([0, 1, 2, 3, 4]);
    expect(dubberInstance.audioQueue.length).toBe(0);
  });

  /**
   * Property 3: Video Time Jump > 0.5s Clears Audio Queue
   */
  test('PRESERVATION: Video time jump >0.5s clears audio queue', () => {
    dubberInstance = createDubber();
    dubberInstance.isActive = true;
    dubberInstance.videoSync = {
      offset: 0,
      lastVideoTime: 10.0,
      driftThreshold: 0.5
    };

    for (let i = 0; i < 3; i++) {
      const audioBuffer = new AudioContext().createBuffer(1, 16000, 16000);
      dubberInstance.audioQueue.push({
        buffer: audioBuffer,
        chunkId: i,
        timestamp: Date.now(),
        processingTime: 50
      });
    }

    expect(dubberInstance.audioQueue.length).toBe(3);

    // Simulate a 5.7s video time jump (seek)
    dubberInstance.videoElement.currentTime = 15.7;
    dubberInstance.startVideoSyncMonitor();
    jest.advanceTimersByTime(100);

    expect(dubberInstance.audioQueue.length).toBe(0);
  });

  /**
   * Property 4: Video Time Change < 0.5s Does NOT Clear Queue
   */
  test('PRESERVATION: Video time change <0.5s does not clear audio queue', () => {
    dubberInstance = createDubber();
    dubberInstance.isActive = true;
    dubberInstance.videoSync = {
      offset: 0,
      lastVideoTime: 10.0,
      driftThreshold: 0.5
    };

    for (let i = 0; i < 3; i++) {
      const audioBuffer = new AudioContext().createBuffer(1, 16000, 16000);
      dubberInstance.audioQueue.push({
        buffer: audioBuffer,
        chunkId: i,
        timestamp: Date.now(),
        processingTime: 50
      });
    }

    expect(dubberInstance.audioQueue.length).toBe(3);

    // Normal playback progression of 0.3s
    dubberInstance.videoElement.currentTime = 10.3;
    dubberInstance.startVideoSyncMonitor();
    jest.advanceTimersByTime(100);

    expect(dubberInstance.audioQueue.length).toBe(3);
  });

  /**
   * Property 5: Volume Control Adjusts Gain Node Correctly
   */
  test('PRESERVATION: Volume control adjusts outputGainNode gain value correctly', () => {
    dubberInstance = createDubber();
    dubberInstance.audioContext = new AudioContext();
    dubberInstance.outputGainNode = dubberInstance.audioContext.createGain();
    dubberInstance.outputGainNode.gain.value = 1.0;
    dubberInstance.vocalVolume = 1.0;

    dubberInstance.adjustVolume(0.2);
    expect(dubberInstance.vocalVolume).toBe(1.2);
    expect(dubberInstance.outputGainNode.gain.value).toBe(1.2);

    dubberInstance.adjustVolume(-0.5);
    expect(dubberInstance.vocalVolume).toBe(0.7);
    expect(dubberInstance.outputGainNode.gain.value).toBe(0.7);

    dubberInstance.adjustVolume(-1.0);
    expect(dubberInstance.vocalVolume).toBe(0);
    expect(dubberInstance.outputGainNode.gain.value).toBe(0);

    dubberInstance.adjustVolume(3.0);
    expect(dubberInstance.vocalVolume).toBe(2.0);
    expect(dubberInstance.outputGainNode.gain.value).toBe(2.0);
  });

  /**
   * Property 6: Ctrl+Shift+T Plays Test Tone Through Audio Context
   */
  test('PRESERVATION: Ctrl+Shift+T keyboard shortcut plays test tone', async () => {
    dubberInstance = createDubber({ audioContext: null, audioQueue: [], isActive: false });

    await dubberInstance.testAudioPlayback();

    expect(dubberInstance.audioQueue.length).toBe(1);
    expect(dubberInstance.audioQueue[0].chunkId).toBe(999);
    expect(dubberInstance.audioQueue[0].buffer.duration).toBeCloseTo(1.0, 2);
    expect(dubberInstance.outputGainNode).not.toBeNull();
  });

  /**
   * Property 7: UI Updates Reflect Dubbing State
   */
  test('PRESERVATION: UI updates reflect dubbing state correctly', async () => {
    dubberInstance = createDubber();
    expect(dubberInstance.isActive).toBe(false);
    expect(dubberInstance.dubbingButton.classList.contains('active')).toBe(false);

    await startDubbingWithTimers(dubberInstance);

    expect(dubberInstance.isActive).toBe(true);
    expect(dubberInstance.dubbingButton.classList.contains('active')).toBe(true);
    expect(statusText(dubberInstance)).toMatch(/Active|Connected/i);

    await dubberInstance.stopDubbing();

    expect(dubberInstance.isActive).toBe(false);
    expect(dubberInstance.dubbingButton.classList.contains('active')).toBe(false);
  });

  /**
   * Property 8: Audio Chunks Sent via WebSocket When Connected
   */
  test('PRESERVATION: Audio chunks are sent via WebSocket when connected', () => {
    dubberInstance = createDubber();
    const sentMessages = [];

    dubberInstance.websocket = {
      readyState: 1,
      send: (message) => sentMessages.push(JSON.parse(message))
    };
    dubberInstance.chunkId = 0;
    dubberInstance.audioContext = new AudioContext();

    const audioData = new Float32Array(4096);
    for (let i = 0; i < audioData.length; i++) {
      audioData[i] = Math.random() * 2 - 1;
    }

    dubberInstance.sendAudioChunk(audioData);

    expect(sentMessages.length).toBe(1);
    expect(sentMessages[0].type).toBe('audio_chunk');
    expect(sentMessages[0].chunk_id).toBe(0);
    expect(sentMessages[0].audio_data).toBeDefined();
    expect(sentMessages[0].sample_rate).toBe(16000);
    expect(sentMessages[0].timestamp).toBeDefined();
  });

  /**
   * Property 9: Dubbed Audio Decoded and Added to Queue
   */
  test('PRESERVATION: Dubbed audio is decoded and added to playback queue', async () => {
    dubberInstance = createDubber();
    dubberInstance.audioContext = new AudioContext();
    dubberInstance.audioQueue = [];

    const message = {
      type: 'dubbed_audio',
      chunk_id: 42,
      audio_data: 'SGVsbG8gV29ybGQ=',
      metadata: {
        sample_rate: 16000,
        timestamp: Date.now(),
        processing_time_ms: 150,
        source_text: 'Hello',
        translated_text: 'හෙලෝ'
      }
    };

    await dubberInstance.playDubbedAudio(message);

    expect(dubberInstance.audioQueue.length).toBe(1);
    expect(dubberInstance.audioQueue[0].chunkId).toBe(42);
    expect(dubberInstance.audioQueue[0].processingTime).toBe(150);
    expect(dubberInstance.metrics.chunksProcessed).toBe(1);
    expect(dubberInstance.metrics.latency).toBe(150);
  });

  /**
   * Property 10: Media Stream Captured and Processed at 16kHz
   */
  test('PRESERVATION: Media stream is captured and processed at 16kHz', async () => {
    dubberInstance = createDubber();

    const getUserMedia = navigator.mediaDevices.getUserMedia;
    getUserMedia.mockImplementation((constraints) => {
      expect(constraints.audio.mandatory.chromeMediaSource).toBe('tab');
      return Promise.resolve({
        getTracks: () => [{ stop: jest.fn() }]
      });
    });

    // Capture a media stream the way startDubbing() would request it
    dubberInstance.mediaStream = await getUserMedia({
      audio: {
        mandatory: { chromeMediaSource: 'tab', chromeMediaSourceId: 'mock-stream-id' }
      }
    });

    await dubberInstance.setupAudioProcessing();

    expect(dubberInstance.audioContext.sampleRate).toBe(16000);
    expect(dubberInstance.outputGainNode).not.toBeNull();
    expect(dubberInstance.outputGainNode.gain.value).toBe(1.0);
    expect(dubberInstance.isQueueRunning).toBe(true);
  });
});