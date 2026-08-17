// Mock Chrome APIs for testing
global.chrome = {
  storage: {
    sync: {
      get: jest.fn((keys, callback) => {
        const mockData = {
          backends: [],
          testMode: false,
          vocalVolume: 1.0,
          musicVolume: 0.3,
          autoReconnect: true,
          showTranslation: true
        };
        
        if (callback) {
          callback(mockData);
        }
        return Promise.resolve(mockData);
      }),
      set: jest.fn((data, callback) => {
        if (callback) callback();
        return Promise.resolve();
      })
    }
  },
  runtime: {
    sendMessage: jest.fn((message) => {
      return Promise.resolve({ success: true, data: {} });
    }),
    onMessage: {
      addListener: jest.fn()
    }
  },
  tabs: {
    query: jest.fn(),
    sendMessage: jest.fn()
  }
};

// Mock AudioContext
global.AudioContext = class AudioContext {
  constructor() {
    this.sampleRate = 16000;
    this.currentTime = 0;
    this.destination = {};
  }
  
  createGain() {
    return {
      gain: { value: 1.0 },
      connect: jest.fn()
    };
  }
  
  createBuffer(channels, length, sampleRate) {
    return {
      duration: length / sampleRate,
      getChannelData: () => new Float32Array(length),
      copyToChannel: jest.fn()
    };
  }
  
  createBufferSource() {
    return {
      buffer: null,
      connect: jest.fn(),
      start: jest.fn(),
      onended: null
    };
  }
  
  createMediaStreamSource() {
    return {
      connect: jest.fn()
    };
  }
  
  createScriptProcessor() {
    return {
      connect: jest.fn(),
      onaudioprocess: null
    };
  }
  
  close() {
    return Promise.resolve();
  }
  
  decodeAudioData(buffer) {
    return Promise.resolve(this.createBuffer(1, 16000, 16000));
  }
};

// Mock WebSocket
global.WebSocket = class WebSocket {
  constructor(url) {
    this.url = url;
    this.readyState = WebSocket.CONNECTING;
    this.CONNECTING = 0;
    this.OPEN = 1;
    this.CLOSING = 2;
    this.CLOSED = 3;
    
    // Simulate connection timeout for expired URLs
    setTimeout(() => {
      if (this.url.includes('unshaven-awaken-preacher') || 
          this.url.includes('expired') || 
          this.url.includes('fake')) {
        this.readyState = WebSocket.CLOSED;
        if (this.onerror) {
          this.onerror(new Error('Connection failed'));
        }
        if (this.onclose) {
          this.onclose({ code: 1006 });
        }
      } else {
        this.readyState = WebSocket.OPEN;
        if (this.onopen) {
          this.onopen();
        }
      }
    }, 100);
  }
  
  send() {}
  close() {
    this.readyState = WebSocket.CLOSED;
    if (this.onclose) {
      this.onclose({ code: 1000 });
    }
  }
  
  static CONNECTING = 0;
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
};

// Mock navigator.mediaDevices
if (!navigator.mediaDevices) {
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true,
    value: {
      getUserMedia: jest.fn(() => {
        return Promise.resolve({
          getTracks: () => [{
            stop: jest.fn()
          }]
        });
      })
    }
  });
}

// Default fetch mock (tests override per-case)
global.fetch = jest.fn(() => Promise.reject(new Error('fetch not mocked in this test')));

// Mock DOM elements
document.body.innerHTML = `
  <div class="ytp-right-controls"></div>
  <video></video>
`;

// Mock requestAnimationFrame
global.requestAnimationFrame = (callback) => setTimeout(callback, 16);
