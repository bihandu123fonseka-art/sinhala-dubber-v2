/**
 * Smart WebSocket Client with Backend Selection and Failover
 */

class WebSocketClient {
  constructor(backends = []) {
    this.backends = backends;
    this.currentBackend = null;
    this.websocket = null;
    this.reconnectAttempts = 0;
    this.maxReconnectAttempts = 5;
    this.reconnectDelay = 1000; // Start with 1 second
    this.isConnecting = false;
    this.shouldReconnect = true;
    
    // Callbacks
    this.onMessage = null;
    this.onConnected = null;
    this.onDisconnected = null;
    this.onError = null;
    
    // Health check
    this.healthCheckInterval = null;
    this.lastMessageTime = Date.now();
    this.pingTimeout = 30000; // 30 seconds
  }
  
  /**
   * Connect to the best available backend
   */
  async connect() {
    if (this.isConnecting || this.isConnected()) {
      console.log('⚠️ Already connecting or connected');
      return;
    }
    
    this.isConnecting = true;
    
    try {
      // Select best backend
      const backend = await this.selectBestBackend();
      
      if (!backend) {
        throw new Error('No healthy backends available');
      }
      
      console.log(`📡 Connecting to: ${backend.name} (${backend.url})`);
      this.currentBackend = backend;
      
      // Create WebSocket connection
      await this.createConnection(backend.url);
      
      // Start health monitoring
      this.startHealthCheck();
      
      this.reconnectAttempts = 0;
      this.reconnectDelay = 1000;
      
      if (this.onConnected) {
        this.onConnected(backend);
      }
      
      console.log('✅ WebSocket connected');
      
    } catch (error) {
      console.error('❌ Connection failed:', error);
      
      if (this.onError) {
        this.onError(error);
      }
      
      // Try to reconnect
      if (this.shouldReconnect) {
        await this.handleReconnect();
      }
    } finally {
      this.isConnecting = false;
    }
  }
  
  /**
   * Create WebSocket connection
   */
  createConnection(url) {
    return new Promise((resolve, reject) => {
      try {
        this.websocket = new WebSocket(url);
        
        // Set up event handlers
        this.websocket.onopen = () => {
          console.log('🔌 WebSocket opened');
          resolve();
        };
        
        this.websocket.onmessage = (event) => {
          this.lastMessageTime = Date.now();
          
          try {
            const message = JSON.parse(event.data);
            
            if (this.onMessage) {
              this.onMessage(message);
            }
          } catch (error) {
            console.error('Failed to parse message:', error);
          }
        };
        
        this.websocket.onerror = (error) => {
          console.error('WebSocket error:', error);
          reject(error);
        };
        
        this.websocket.onclose = (event) => {
          console.log('🔌 WebSocket closed:', event.code, event.reason);
          this.stopHealthCheck();
          
          if (this.onDisconnected) {
            this.onDisconnected(event);
          }
          
          // Auto-reconnect if not manually closed
          if (this.shouldReconnect && event.code !== 1000) {
            this.handleReconnect();
          }
        };
        
        // Connection timeout
        setTimeout(() => {
          if (this.websocket && this.websocket.readyState !== WebSocket.OPEN) {
            reject(new Error('Connection timeout'));
            this.websocket.close();
          }
        }, 10000);
        
      } catch (error) {
        reject(error);
      }
    });
  }
  
  /**
   * Select the best available backend
   */
  async selectBestBackend() {
    console.log('🔍 Selecting best backend...');
    
    if (!this.backends || this.backends.length === 0) {
      console.error('❌ No backends configured');
      return null;
    }
    
    // Test all backends in parallel
    const healthChecks = this.backends.map(backend => 
      this.testBackend(backend)
        .then(result => ({ backend, ...result, success: true }))
        .catch(error => ({ backend, success: false, error: error.message }))
    );
    
    const results = await Promise.all(healthChecks);
    
    // Filter healthy backends
    const healthy = results.filter(r => r.success && r.healthy);
    
    if (healthy.length === 0) {
      console.warn('⚠️ No healthy backends found, trying all backends...');
      // Fall back to any backend
      return this.backends.sort((a, b) => a.priority - b.priority)[0];
    }
    
    // Sort by priority, then by latency
    healthy.sort((a, b) => {
      if (a.backend.priority !== b.backend.priority) {
        return a.backend.priority - b.backend.priority;
      }
      return (a.latency || 999999) - (b.latency || 999999);
    });
    
    const selected = healthy[0].backend;
    console.log(`✅ Selected: ${selected.name} (latency: ${healthy[0].latency}ms)`);
    
    return selected;
  }
  
  /**
   * Test backend health
   */
  async testBackend(backend) {
    const startTime = Date.now();
    
    try {
      // Convert WebSocket URL to HTTP for health check
      const healthUrl = backend.url
        .replace('ws://', 'http://')
        .replace('wss://', 'https://')
        .replace('/ws', '/health');
      
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 5000);
      
      const response = await fetch(healthUrl, {
        signal: controller.signal,
        headers: { 'Content-Type': 'application/json' }
      });
      
      clearTimeout(timeoutId);
      
      const latency = Date.now() - startTime;
      
      if (response.ok) {
        const data = await response.json();
        
        return {
          healthy: data.status === 'healthy' && data.models_loaded,
          latency,
          modelsLoaded: data.models_loaded,
          gpuAvailable: data.gpu_available,
          backend: data.backend
        };
      } else {
        throw new Error(`HTTP ${response.status}`);
      }
      
    } catch (error) {
      console.warn(`❌ Backend ${backend.name} health check failed:`, error.message);
      throw error;
    }
  }
  
  /**
   * Handle reconnection with exponential backoff
   */
  async handleReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('❌ Max reconnection attempts reached');
      return;
    }
    
    this.reconnectAttempts++;
    const delay = Math.min(this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1), 30000);
    
    console.log(`🔄 Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts}/${this.maxReconnectAttempts})`);
    
    await new Promise(resolve => setTimeout(resolve, delay));
    
    await this.connect();
  }
  
  /**
   * Start health check monitoring
   */
  startHealthCheck() {
    this.healthCheckInterval = setInterval(() => {
      // Check if we've received any messages recently
      const timeSinceLastMessage = Date.now() - this.lastMessageTime;
      
      if (timeSinceLastMessage > this.pingTimeout) {
        console.warn('⚠️ No messages received, connection may be dead');
        this.disconnect();
        
        if (this.shouldReconnect) {
          this.connect();
        }
      } else {
        // Send ping to keep connection alive
        this.sendPing();
      }
    }, 15000); // Check every 15 seconds
  }
  
  /**
   * Stop health check monitoring
   */
  stopHealthCheck() {
    if (this.healthCheckInterval) {
      clearInterval(this.healthCheckInterval);
      this.healthCheckInterval = null;
    }
  }
  
  /**
   * Send ping message
   */
  sendPing() {
    if (this.isConnected()) {
      try {
        this.send({ type: 'ping', timestamp: Date.now() });
      } catch (error) {
        console.error('Failed to send ping:', error);
      }
    }
  }
  
  /**
   * Send message through WebSocket
   */
  send(message) {
    if (!this.isConnected()) {
      throw new Error('WebSocket not connected');
    }
    
    try {
      const data = typeof message === 'string' ? message : JSON.stringify(message);
      this.websocket.send(data);
    } catch (error) {
      console.error('Failed to send message:', error);
      throw error;
    }
  }
  
  /**
   * Disconnect WebSocket
   */
  disconnect() {
    console.log('🛑 Disconnecting WebSocket...');
    
    this.shouldReconnect = false;
    this.stopHealthCheck();
    
    if (this.websocket) {
      try {
        this.websocket.close(1000, 'Client disconnect');
      } catch (error) {
        console.error('Error closing WebSocket:', error);
      }
      
      this.websocket = null;
    }
    
    this.currentBackend = null;
    this.reconnectAttempts = 0;
  }
  
  /**
   * Check if connected
   */
  isConnected() {
    return this.websocket && this.websocket.readyState === WebSocket.OPEN;
  }
  
  /**
   * Get current backend info
   */
  getCurrentBackend() {
    return this.currentBackend;
  }
  
  /**
   * Update backends list
   */
  updateBackends(backends) {
    this.backends = backends;
    console.log(`📡 Updated backends: ${backends.length} configured`);
  }
  
  /**
   * Force switch to a specific backend
   */
  async switchBackend(backendName) {
    console.log(`🔄 Switching to backend: ${backendName}`);
    
    const backend = this.backends.find(b => b.name === backendName);
    
    if (!backend) {
      throw new Error(`Backend '${backendName}' not found`);
    }
    
    // Disconnect current
    this.disconnect();
    
    // Connect to new backend
    this.shouldReconnect = true;
    this.currentBackend = backend;
    
    await this.createConnection(backend.url);
    this.startHealthCheck();
    
    console.log(`✅ Switched to: ${backendName}`);
  }
}

// Export for use in extension
if (typeof module !== 'undefined' && module.exports) {
  module.exports = WebSocketClient;
}
