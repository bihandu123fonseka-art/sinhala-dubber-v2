/**
 * Sinhala Dubber - Popup Script
 */

// DOM elements
const toggleBtn = document.getElementById('toggle-btn');
const predubBtn = document.getElementById('predub-btn');
const settingsBtn = document.getElementById('settings-btn');
const helpBtn = document.getElementById('help-btn');
const optionsLink = document.getElementById('options-link');
const statusIndicator = document.getElementById('status-indicator');
const backendName = document.getElementById('backend-name');
const latency = document.getElementById('latency');

let isActive = false;
let isPreDubActive = false;

// Initialize
async function init() {
  // Load status
  await updateStatus();
  
  // Set up event listeners
  toggleBtn.addEventListener('click', toggleDubbing);
  predubBtn.addEventListener('click', togglePreDub);
  settingsBtn.addEventListener('click', openSettings);
  helpBtn.addEventListener('click', openHelp);
  optionsLink.addEventListener('click', (e) => {
    e.preventDefault();
    openSettings();
  });
  
  // Auto-refresh status every 2 seconds
  setInterval(updateStatus, 2000);
}

// Update status display
async function updateStatus() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    
    if (tab && tab.url && tab.url.includes('youtube.com/watch')) {
      // Get status from background
      const response = await chrome.runtime.sendMessage({ type: 'GET_STATUS' });
      
      if (response.success) {
        const { enabled, activeTab, backend } = response.data;
        
        isActive = enabled && activeTab;
        
        // Get metrics from content script if active
        if (isActive && activeTab) {
          try {
            const metricsResponse = await chrome.tabs.sendMessage(tab.id, { 
              type: 'GET_METRICS' 
            });
            
            if (metricsResponse && metricsResponse.success) {
              const metrics = metricsResponse.data;
              
              // Update latency display
              if (metrics.latency) {
                latency.textContent = `${Math.round(metrics.latency)}ms`;
                
                // Color code based on latency
                if (metrics.latency < 150) {
                  latency.style.color = '#00ff00';
                } else if (metrics.latency < 250) {
                  latency.style.color = '#ffaa00';
                } else {
                  latency.style.color = '#ff4444';
                }
              }
              
              // Show chunks processed
              if (metrics.chunksProcessed > 0) {
                const chunksEl = document.getElementById('chunks-processed');
                if (chunksEl) {
                  chunksEl.textContent = metrics.chunksProcessed;
                }
              }
            }
          } catch (error) {
            // Content script not ready yet
            console.log('Metrics not available yet');
          }
          
          // Keep the Dub First button in sync
          try {
            const predubResponse = await chrome.tabs.sendMessage(tab.id, { 
              type: 'GET_PRE_DUB_STATUS' 
            });
            if (predubResponse && predubResponse.success) {
              isPreDubActive = predubResponse.data.active;
              updatePreDubUI();
            }
          } catch (error) {
            console.log('Pre-Dub status not available yet');
          }
        }
        
        // Update UI
        updateStatusUI(isActive, backend);
      }
    } else {
      // Not on YouTube
      updateStatusUI(false, null, 'Not on YouTube');
    }
  } catch (error) {
    console.error('Failed to update status:', error);
  }
}

function updateStatusUI(active, backend, message = null) {
  const statusDot = statusIndicator.querySelector('.status-dot');
  const statusText = statusIndicator.querySelector('.status-text');
  const btnIcon = toggleBtn.querySelector('.btn-icon');
  const btnText = toggleBtn.querySelector('.btn-text');
  
  if (active) {
    statusDot.classList.add('active');
    statusText.textContent = 'Active';
    toggleBtn.classList.add('active');
    btnIcon.textContent = '⏸️';
    btnText.textContent = 'Stop Dubbing';
    backendName.textContent = backend || 'Unknown';
  } else {
    statusDot.classList.remove('active');
    statusText.textContent = message || 'Inactive';
    toggleBtn.classList.remove('active');
    btnIcon.textContent = '▶️';
    btnText.textContent = 'Start Dubbing';
    backendName.textContent = '-';
    latency.textContent = '-';
  }
}

// Toggle dubbing
async function toggleDubbing() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    
    if (!tab || !tab.url || !tab.url.includes('youtube.com/watch')) {
      alert('Please open a YouTube video first');
      return;
    }
    
    // Send toggle message to content script
    await chrome.tabs.sendMessage(tab.id, { type: 'TOGGLE_DUBBING' });
    
    // Update status immediately
    setTimeout(updateStatus, 500);
    
  } catch (error) {
    console.error('Failed to toggle dubbing:', error);
    alert(`Error: ${error.message}`);
  }
}

// Toggle Pre-Dub (Dub First) mode
async function togglePreDub() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    
    if (!tab || !tab.url || !tab.url.includes('youtube.com/watch')) {
      alert('Please open a YouTube video first');
      return;
    }
    
    if (isActive) {
      alert('Stop live dubbing first, then use Dub First');
      return;
    }
    
    const response = await chrome.tabs.sendMessage(tab.id, { type: 'TOGGLE_PRE_DUB' });
    
    if (response && response.success) {
      isPreDubActive = response.data.active;
      updatePreDubUI();
    }
    
    // Update status immediately
    setTimeout(updateStatus, 500);
    
  } catch (error) {
    console.error('Failed to toggle Pre-Dub:', error);
    alert(`Error: ${error.message}`);
  }
}

function updatePreDubUI() {
  const btnIcon = predubBtn.querySelector('.btn-icon');
  const btnText = predubBtn.querySelector('.btn-text');
  
  if (isPreDubActive) {
    predubBtn.classList.add('active');
    btnIcon.textContent = '⏹️';
    btnText.textContent = 'Stop & Dub';
  } else {
    predubBtn.classList.remove('active');
    btnIcon.textContent = '⏱️';
    btnText.textContent = 'Dub First';
  }
}

// Open settings
function openSettings() {
  chrome.runtime.openOptionsPage();
}

// Open help
function openHelp() {
  chrome.tabs.create({
    url: 'https://github.com/yourusername/sinhala-dubber-v2#usage'
  });
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', init);
