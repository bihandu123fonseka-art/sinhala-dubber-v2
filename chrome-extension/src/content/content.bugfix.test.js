/**
 * Bug Condition Exploration Test for WebSocket Connection Timeout Fix
 *
 * **Validates: Requirements 2.1, 2.2, 2.4, 2.5, 2.7, 2.8**
 *
 * These tests run against the REAL SinhalaDubber implementation in content.js
 * and verify the expected behavior after the fix:
 * - Empty backends array -> automatic test mode activation
 * - Unreachable backend -> health check fails quickly with actionable error
 * - Error messages -> user-friendly with clear guidance
 * - No fallback to the hardcoded expired ngrok URL
 * - Health check is performed BEFORE any WebSocket connection attempt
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

describe('Bug Condition Exploration: WebSocket Connection Timeout', () => {
  let dubberInstance;

  beforeEach(() => {
    // Reset DOM
    document.body.innerHTML = `
      <div class="ytp-right-controls"></div>
      <video></video>
    `;

    // Reset mocks
    jest.clearAllMocks();
    jest.useFakeTimers();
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
   * Test Case 1: Empty Backends Array
   *
   * When the backends array is empty, the fixed system enters test mode
   * immediately instead of falling back to the hardcoded expired URL.
   */
  test('FIXED: Empty backends array enters test mode automatically (no timeout)', async () => {
    // Mock empty backends in storage
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [],
        testMode: false
      });
    });

    const startTime = Date.now();

    dubberInstance = createDubber();
    await dubberInstance.startDubbing();

    const endTime = Date.now();

    // Enters test mode immediately (no 10-second wait)
    expect(endTime - startTime).toBeLessThan(1000);

    // Test mode active
    expect(dubberInstance.testModeInterval).toBeDefined();
    expect(dubberInstance.isActive).toBe(true);
    expect(statusText(dubberInstance)).toMatch(/Test Mode/i);

    // No WebSocket connection attempted
    expect(dubberInstance.websocket).toBeNull();

    // Demo audio queued for playback
    expect(dubberInstance.audioQueue.length).toBeGreaterThanOrEqual(1);

    // No cryptic timeout error
    expect(statusText(dubberInstance)).not.toMatch(/WebSocket connection timeout/i);
  });

  /**
   * Test Case 2: All Backends Disabled
   *
   * When every configured backend is disabled, the fixed system treats this
   * the same as an empty backends array and enters test mode.
   */
  test('FIXED: All backends disabled enters test mode automatically', async () => {
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [
          { name: 'Disabled 1', url: 'wss://one.example.com/ws', priority: 1, enabled: false },
          { name: 'Disabled 2', url: 'wss://two.example.com/ws', priority: 2, enabled: false }
        ],
        testMode: false
      });
    });

    dubberInstance = createDubber();
    await dubberInstance.startDubbing();

    expect(dubberInstance.testModeInterval).toBeDefined();
    expect(dubberInstance.isActive).toBe(true);
    expect(statusText(dubberInstance)).toMatch(/Test Mode/i);
    expect(dubberInstance.websocket).toBeNull();
  });

  /**
   * Test Case 3: Expired/Unreachable Backend URL
   *
   * The fixed system performs a health check first. When the health check
   * fails quickly, an actionable error is shown and no WebSocket is attempted.
   */
  test('FIXED: Expired backend fails health check quickly with actionable error', async () => {
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [
          { name: 'Expired', url: 'wss://expired-tunnel.ngrok-free.dev/ws', priority: 1, enabled: true }
        ],
        testMode: false
      });
    });

    let healthChecked = false;
    global.fetch = jest.fn((url) => {
      if (url.includes('/health')) {
        healthChecked = true;
      }
      return Promise.reject(new Error('Backend offline'));
    });

    const startTime = Date.now();

    dubberInstance = createDubber();
    await dubberInstance.startDubbing();

    const endTime = Date.now();

    // Health check was performed
    expect(healthChecked).toBe(true);

    // Failed quickly (well under the old 10-second timeout)
    expect(endTime - startTime).toBeLessThan(4000);

    // No WebSocket connection attempted
    expect(dubberInstance.websocket).toBeNull();

    // Error message is user-friendly with actionable guidance
    expect(statusText(dubberInstance)).toMatch(/offline|settings|Test Mode/i);
    expect(statusText(dubberInstance)).not.toMatch(/WebSocket connection timeout/i);
    expect(statusText(dubberInstance)).toMatch(/Check.*settings|enable.*Test Mode/i);
  });

  /**
   * Test Case 4: No Health Check Means No WebSocket
   *
   * The WebSocket connection is only attempted AFTER the health check passes.
   */
  test('FIXED: Health check runs before any WebSocket connection attempt', async () => {
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [
          { name: 'Test', url: 'wss://test-backend.ngrok-free.dev/ws', priority: 1, enabled: true }
        ],
        testMode: false
      });
    });

    let healthCheckPerformed = false;
    global.fetch = jest.fn((url) => {
      if (url.includes('/health')) {
        healthCheckPerformed = true;
        return Promise.reject(new Error('Backend offline'));
      }
      return Promise.reject(new Error('Unexpected fetch'));
    });

    dubberInstance = createDubber();
    await dubberInstance.startDubbing();

    expect(healthCheckPerformed).toBe(true);
    expect(dubberInstance.websocket).toBeNull();
  });

  /**
   * Test Case 5: Empty Backends Do NOT Fall Back to the Hardcoded URL
   *
   * The expired hardcoded URL must never be used. Empty backends trigger
   * test mode, which performs no network calls at all.
   */
  test('FIXED: Empty backends never fall back to the hardcoded expired URL', async () => {
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [],
        testMode: false
      });
    });

    let anyFetch = false;
    global.fetch = jest.fn(() => {
      anyFetch = true;
      return Promise.resolve({ ok: true, json: async () => ({ status: 'healthy' }) });
    });

    dubberInstance = createDubber();
    await dubberInstance.startDubbing();

    // Test mode activated instead of connecting
    expect(dubberInstance.websocket).toBeNull();
    expect(statusText(dubberInstance)).toMatch(/Test Mode/i);

    // No network calls at all (no health check, no connection)
    expect(anyFetch).toBe(false);
  });

  /**
   * Test Case 6: Test Mode Setting Takes Precedence
   *
   * When test mode is enabled in settings, dubbing skips the backend
   * entirely even when valid backends are configured.
   */
  test('FIXED: Test mode setting takes precedence over valid backends', async () => {
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [
          { name: 'Valid', url: 'wss://valid-backend.example.com/ws', priority: 1, enabled: true }
        ],
        testMode: true
      });
    });

    let anyFetch = false;
    global.fetch = jest.fn(() => {
      anyFetch = true;
      return Promise.resolve({ ok: true, json: async () => ({ status: 'healthy' }) });
    });

    dubberInstance = createDubber();
    await dubberInstance.startDubbing();

    expect(dubberInstance.testModeInterval).toBeDefined();
    expect(dubberInstance.isActive).toBe(true);
    expect(statusText(dubberInstance)).toMatch(/Test Mode/i);
    expect(dubberInstance.websocket).toBeNull();
    expect(anyFetch).toBe(false);
  });

  /**
   * Test Case 7: Positive Control - Valid Backend Connects Normally
   *
   * With a healthy backend, the fix must not disturb the normal flow:
   * health check passes -> WebSocket connects -> dubbing activates.
   */
  test('FIXED: Valid healthy backend connects normally through health check', async () => {
    chrome.storage.sync.get.mockImplementation(() => {
      return Promise.resolve({
        backends: [
          { name: 'Valid', url: 'wss://valid-backend.example.com/ws', priority: 1, enabled: true }
        ],
        testMode: false
      });
    });

    global.fetch = jest.fn(() => {
      return Promise.resolve({
        ok: true,
        json: async () => ({ status: 'healthy', models_loaded: true })
      });
    });

    dubberInstance = createDubber();
    await startDubbingWithTimers(dubberInstance);

    expect(dubberInstance.websocket).not.toBeNull();
    expect(dubberInstance.isActive).toBe(true);
    expect(dubberInstance.dubbingButton.classList.contains('active')).toBe(true);
    expect(statusText(dubberInstance)).toMatch(/Active|Connected/i);
  });
});