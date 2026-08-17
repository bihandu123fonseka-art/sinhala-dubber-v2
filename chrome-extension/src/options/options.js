// Sinhala Dubber - Options Page Script

let backends = [];

// Load settings on page load
document.addEventListener('DOMContentLoaded', () => {
  loadSettings();
  
  // Add event listeners
  document.getElementById('add-backend-btn').addEventListener('click', addBackend);
  document.getElementById('save-settings-btn').addEventListener('click', saveSettings);
  document.getElementById('reset-defaults-btn').addEventListener('click', loadDefaults);
});

async function loadSettings() {
  try {
    const result = await chrome.storage.sync.get([
      'backends',
      'vocalVolume',
      'musicVolume',
      'autoReconnect',
      'showTranslation',
      'testMode'
    ]);
    
    backends = result.backends || [
      {
        name: 'Hugging Face Spaces (Example)',
        url: 'wss://yourspace.hf.space/ws',
        priority: 1,
        enabled: true
      }
    ];
    
    document.getElementById('vocal-volume').value = (result.vocalVolume || 1.0) * 100;
    document.getElementById('music-volume').value = (result.musicVolume || 0.3) * 100;
    document.getElementById('auto-reconnect').checked = result.autoReconnect !== false;
    document.getElementById('show-translation').checked = result.showTranslation !== false;
    document.getElementById('test-mode').checked = result.testMode || false;
    
    updateVolumeDisplay();
    renderBackends();
    
  } catch (error) {
    showStatus('Failed to load settings: ' + error.message, 'error');
  }
}

function renderBackends() {
  const container = document.getElementById('backends-list');
  container.innerHTML = '';
  
  backends.forEach((backend, index) => {
    const div = document.createElement('div');
    div.className = 'backend-item';
    div.innerHTML = `
      <input type="text" class="backend-name" placeholder="Backend Name" value="${backend.name}" data-index="${index}">
      <input type="url" class="backend-url" placeholder="WebSocket URL (wss://...)" value="${backend.url}" data-index="${index}">
      <label>
        Priority: <input type="number" class="backend-priority" min="1" max="10" value="${backend.priority}" data-index="${index}" style="width: 60px;">
      </label>
      <label>
        <input type="checkbox" class="backend-enabled" ${backend.enabled ? 'checked' : ''} data-index="${index}">
        Enabled
      </label>
      <button class="test-backend-btn" data-index="${index}">Test Connection</button>
      <button class="remove-backend-btn btn-danger" data-index="${index}">Remove</button>
    `;
    
    // Add event listeners
    div.querySelector('.backend-name').addEventListener('change', (e) => {
      updateBackend(index, 'name', e.target.value);
    });
    div.querySelector('.backend-url').addEventListener('change', (e) => {
      updateBackend(index, 'url', e.target.value);
    });
    div.querySelector('.backend-priority').addEventListener('change', (e) => {
      updateBackend(index, 'priority', parseInt(e.target.value));
    });
    div.querySelector('.backend-enabled').addEventListener('change', (e) => {
      updateBackend(index, 'enabled', e.target.checked);
    });
    div.querySelector('.test-backend-btn').addEventListener('click', () => {
      testBackend(index);
    });
    div.querySelector('.remove-backend-btn').addEventListener('click', () => {
      removeBackend(index);
    });
    
    container.appendChild(div);
  });
}

function updateBackend(index, field, value) {
  backends[index][field] = value;
}

function addBackend() {
  backends.push({
    name: 'New Backend',
    url: 'wss://',
    priority: backends.length + 1,
    enabled: true
  });
  renderBackends();
}

function removeBackend(index) {
  if (confirm('Remove this backend?')) {
    backends.splice(index, 1);
    renderBackends();
  }
}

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
      signal: controller.signal,
      headers: {
        'ngrok-skip-browser-warning': '1'
      }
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

async function saveSettings() {
  try {
    const settings = {
      backends: backends,
      vocalVolume: parseInt(document.getElementById('vocal-volume').value) / 100,
      musicVolume: parseInt(document.getElementById('music-volume').value) / 100,
      autoReconnect: document.getElementById('auto-reconnect').checked,
      showTranslation: document.getElementById('show-translation').checked,
      testMode: document.getElementById('test-mode').checked
    };
    
    await chrome.storage.sync.set(settings);
    
    showStatus('✅ Settings saved successfully!', 'success');
    
    // Hide status after 3 seconds
    setTimeout(() => {
      document.getElementById('status').style.display = 'none';
    }, 3000);
    
  } catch (error) {
    showStatus('❌ Failed to save settings: ' + error.message, 'error');
  }
}

function loadDefaults() {
  if (!confirm('Reset all settings to defaults?')) return;
  
  backends = [
    {
      name: 'Hugging Face Spaces',
      url: 'wss://yourspace.hf.space/ws',
      priority: 1,
      enabled: true
    }
  ];
  
  document.getElementById('vocal-volume').value = 100;
  document.getElementById('music-volume').value = 30;
  document.getElementById('auto-reconnect').checked = true;
  document.getElementById('show-translation').checked = true;
  
  updateVolumeDisplay();
  renderBackends();
  showStatus('Settings reset to defaults. Click Save to apply.', 'success');
}

function updateVolumeDisplay() {
  const vocalVolume = document.getElementById('vocal-volume').value;
  const musicVolume = document.getElementById('music-volume').value;
  
  document.getElementById('vocal-volume-display').textContent = vocalVolume + '%';
  document.getElementById('music-volume-display').textContent = musicVolume + '%';
}

// Update volume display when sliders change
document.getElementById('vocal-volume').addEventListener('input', updateVolumeDisplay);
document.getElementById('music-volume').addEventListener('input', updateVolumeDisplay);

function showStatus(message, type) {
  const status = document.getElementById('status');
  status.textContent = message;
  status.className = 'status ' + type;
}
