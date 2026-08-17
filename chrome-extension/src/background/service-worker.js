/**
 * Sinhala Dubber - Background Service Worker
 * Handles tab capture, audio streaming, and WebSocket connections
 */

// State management
const state = {
  activeTabs: new Map(), // tabId -> { stream, connection, status }
  backends: [],
  currentBackend: null,
  isEnabled: false
};

// Initialize extension
chrome.runtime.onInstalled.addListener(async () => {
  console.log('🚀 Sinhala Dubber installed');
  
  // Set default settings (no hardcoded backend URL - user must add their own)
  await chrome.storage.sync.set({
    enabled: false,
    backends: [],
    vocalVolume: 1.0,
    musicVolume: 0.3,
    latency: 'balanced', // low, balanced, high-quality
    autoReconnect: true,
    testMode: false
  });
  
  // Load backends
  await loadBackends();
});

// Load backends from storage
async function loadBackends() {
  const result = await chrome.storage.sync.get(['backends']);
  if (result.backends) {
    state.backends = result.backends.filter(b => b.enabled);
    state.currentBackend = state.backends.find(b => b.priority === 1);
    console.log(`📡 Loaded ${state.backends.length} backends`);
  }
}

// Listen for messages from content scripts
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  console.log('📨 Message received:', message.type);
  
  switch (message.type) {
    case 'START_DUBBING':
      handleStartDubbing(sender.tab.id, message.data)
        .then(result => sendResponse({ success: true, data: result }))
        .catch(error => sendResponse({ success: false, error: error.message }));
      return true; // Keep channel open for async response
    
    case 'STOP_DUBBING':
      handleStopDubbing(sender.tab.id)
        .then(() => sendResponse({ success: true }))
        .catch(error => sendResponse({ success: false, error: error.message }));
      return true;
    
    case 'GET_STATUS':
      sendResponse({
        success: true,
        data: {
          enabled: state.isEnabled,
          activeTab: state.activeTabs.has(sender.tab.id),
          backend: state.currentBackend?.name,
          backends: state.backends.length
        }
      });
      break;
    
    case 'TEST_BACKEND':
      testBackend(message.data.url)
        .then(result => sendResponse({ success: true, data: result }))
        .catch(error => sendResponse({ success: false, error: error.message }));
      return true;
    
    default:
      sendResponse({ success: false, error: 'Unknown message type' });
  }
});

// Start dubbing for a tab
async function handleStartDubbing(tabId, _data) {
  console.log(`🎙️ Starting dubbing for tab ${tabId}`);
  
  try {
    // If already active, stop it first
    if (state.activeTabs.has(tabId)) {
      console.log('⚠️ Dubbing already active, stopping first...');
      await handleStopDubbing(tabId);
      // Wait a bit for cleanup
      await new Promise(resolve => setTimeout(resolve, 500));
    }
    
    // Get tab capture stream ID (requires audio/video to be playing)
    const streamId = await chrome.tabCapture.getMediaStreamId({
      consumerTabId: tabId
    });
    
    if (!streamId) {
      throw new Error('Failed to get media stream ID. Make sure the video is playing.');
    }
    
    console.log(`✅ Got streamId: ${streamId}`);
    
    // Store tab state
    state.activeTabs.set(tabId, {
      streamId,
      status: 'initializing',
      startTime: Date.now()
    });
    
    state.isEnabled = true;
    
    // Get the first enabled backend from storage
    const storageResult = await chrome.storage.sync.get(['backends']);
    const allBackends = storageResult.backends || [];
    const enabledBackend = allBackends.filter(b => b.enabled).sort((a, b) => a.priority - b.priority)[0];
    const backend = enabledBackend?.url || null;
    
    console.log(`✅ Using backend: ${backend || 'none (test mode)'}`);
    
    return {
      streamId,
      backend
    };
    
  } catch (error) {
    console.error('❌ Failed to start dubbing:', error);
    state.activeTabs.delete(tabId);
    throw error;
  }
}

// Stop dubbing for a tab
async function handleStopDubbing(tabId) {
  console.log(`🛑 Stopping dubbing for tab ${tabId}`);
  
  const tabState = state.activeTabs.get(tabId);
  if (!tabState) {
    console.log('ℹ️ Tab not active, nothing to stop');
    return; // Already stopped
  }
  
  // Clean up tab state
  state.activeTabs.delete(tabId);
  
  if (state.activeTabs.size === 0) {
    state.isEnabled = false;
  }
  
  // Notify content script to clean up
  try {
    await chrome.tabs.sendMessage(tabId, { type: 'DUBBING_STOPPED' });
  } catch (error) {
    console.log('Could not notify content script:', error.message);
  }
  
  console.log('✅ Dubbing stopped');
}

// Test backend connection
async function testBackend(url) {
  console.log(`🧪 Testing backend: ${url}`);
  
  try {
    // Convert ws/wss to http/https for health check
    const healthUrl = url.replace('ws://', 'http://').replace('wss://', 'https://').replace('/ws', '/health');
    
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 5000);
    
    const response = await fetch(healthUrl, {
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        'ngrok-skip-browser-warning': '1'
      }
    });
    
    clearTimeout(timeoutId);
    
    if (response.ok) {
      const data = await response.json();
      return {
        status: 'healthy',
        latency: Date.now() - performance.now(),
        modelsLoaded: data.models_loaded,
        gpuAvailable: data.gpu_available,
        backend: data.backend || 'unknown'
      };
    } else {
      throw new Error(`HTTP ${response.status}`);
    }
    
  } catch (error) {
    console.error('❌ Backend test failed:', error);
    throw new Error(`Connection failed: ${error.message}`);
  }
}

// Handle tab updates
chrome.tabs.onUpdated.addListener((tabId, changeInfo, _tab) => {
  // Stop dubbing if tab navigates away from YouTube
  if (changeInfo.url && state.activeTabs.has(tabId)) {
    if (!changeInfo.url.includes('youtube.com/watch')) {
      handleStopDubbing(tabId);
    }
  }
});

// Handle tab removal
chrome.tabs.onRemoved.addListener((tabId) => {
  if (state.activeTabs.has(tabId)) {
    handleStopDubbing(tabId);
  }
});

// Keyboard shortcuts
chrome.commands.onCommand.addListener(async (command) => {
  console.log(`⌨️ Command: ${command}`);
  
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  
  switch (command) {
    case 'toggle-dubbing':
      // Toggle dubbing on current tab
      if (state.activeTabs.has(tab.id)) {
        await handleStopDubbing(tab.id);
        chrome.tabs.sendMessage(tab.id, { type: 'DUBBING_STOPPED' });
      } else {
        chrome.tabs.sendMessage(tab.id, { type: 'TOGGLE_DUBBING' });
      }
      break;
    
    case 'increase-vocal-volume':
      chrome.tabs.sendMessage(tab.id, { type: 'ADJUST_VOLUME', delta: 0.1 });
      break;
    
    case 'decrease-vocal-volume':
      chrome.tabs.sendMessage(tab.id, { type: 'ADJUST_VOLUME', delta: -0.1 });
      break;
  }
});

// Periodic health check
setInterval(async () => {
  if (state.backends.length === 0) {
    await loadBackends();
  }
}, 60000); // Check every minute

console.log('✅ Service worker ready');
