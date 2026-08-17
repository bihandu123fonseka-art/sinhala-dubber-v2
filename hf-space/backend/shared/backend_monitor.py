"""
Backend Health Monitor and Smart Failover System
Monitors multiple backend servers and provides automatic failover
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Callable
from urllib.parse import urlparse

import aiohttp

logger = logging.getLogger(__name__)


class BackendStatus(Enum):
    """Backend health status"""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"
    INITIALIZING = "initializing"


class BackendType(Enum):
    """Backend deployment type"""
    HUGGINGFACE_SPACES = "huggingface-spaces"
    GOOGLE_COLAB = "google-colab"
    LOCAL_SERVER = "local-server"
    BROWSER_FALLBACK = "browser-fallback"


@dataclass
class BackendMetrics:
    """Backend performance metrics"""
    latency_ms: float = 0.0
    success_rate: float = 1.0
    active_connections: int = 0
    total_requests: int = 0
    error_count: int = 0
    last_error: Optional[str] = None
    uptime_seconds: float = 0.0
    gpu_available: bool = False
    models_loaded: bool = False


@dataclass
class Backend:
    """Backend server configuration"""
    name: str
    url: str
    backend_type: BackendType
    priority: int = 1  # Lower = higher priority
    enabled: bool = True
    
    # Health check config
    health_check_interval: int = 30  # seconds
    health_check_timeout: int = 5  # seconds
    max_failures: int = 3
    
    # Runtime state
    status: BackendStatus = BackendStatus.UNKNOWN
    metrics: BackendMetrics = field(default_factory=BackendMetrics)
    consecutive_failures: int = 0
    last_health_check: float = 0.0
    last_successful_request: float = 0.0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "url": self.url,
            "backend_type": self.backend_type.value,
            "priority": self.priority,
            "enabled": self.enabled,
            "status": self.status.value,
            "metrics": {
                "latency_ms": self.metrics.latency_ms,
                "success_rate": round(self.metrics.success_rate, 3),
                "active_connections": self.metrics.active_connections,
                "total_requests": self.metrics.total_requests,
                "error_count": self.metrics.error_count,
                "uptime_seconds": round(self.metrics.uptime_seconds, 1),
                "gpu_available": self.metrics.gpu_available,
                "models_loaded": self.metrics.models_loaded
            },
            "consecutive_failures": self.consecutive_failures,
            "last_health_check": self.last_health_check
        }


class BackendMonitor:
    """
    Monitors multiple backend servers and provides health status
    """
    
    def __init__(self, check_interval: int = 30):
        """
        Initialize backend monitor
        
        Args:
            check_interval: Seconds between health checks
        """
        self.backends: Dict[str, Backend] = {}
        self.check_interval = check_interval
        self.monitoring = False
        self.monitor_task: Optional[asyncio.Task] = None
        self.session: Optional[aiohttp.ClientSession] = None
        
        # Callbacks
        self.on_backend_down: Optional[Callable] = None
        self.on_backend_up: Optional[Callable] = None
        self.on_failover: Optional[Callable] = None
        
        logger.info(f"🔍 Backend monitor initialized (interval: {check_interval}s)")
    
    def add_backend(self, backend: Backend):
        """Add a backend to monitor"""
        self.backends[backend.name] = backend
        logger.info(f"➕ Added backend: {backend.name} ({backend.url}) [Priority: {backend.priority}]")
    
    def remove_backend(self, name: str):
        """Remove a backend"""
        if name in self.backends:
            del self.backends[name]
            logger.info(f"➖ Removed backend: {name}")
    
    def get_backend(self, name: str) -> Optional[Backend]:
        """Get backend by name"""
        return self.backends.get(name)
    
    def get_all_backends(self) -> List[Backend]:
        """Get all backends"""
        return list(self.backends.values())
    
    def get_healthy_backends(self) -> List[Backend]:
        """Get all healthy backends sorted by priority"""
        healthy = [
            b for b in self.backends.values()
            if b.enabled and b.status == BackendStatus.HEALTHY
        ]
        return sorted(healthy, key=lambda b: (b.priority, -b.metrics.success_rate))
    
    def get_best_backend(self) -> Optional[Backend]:
        """Get the best available backend"""
        healthy = self.get_healthy_backends()
        return healthy[0] if healthy else None
    
    async def check_backend_health(self, backend: Backend) -> bool:
        """
        Check health of a single backend
        
        Returns:
            True if healthy, False otherwise
        """
        if not backend.enabled:
            return False
        
        try:
            start_time = time.time()
            
            # Parse URL and construct health endpoint
            parsed = urlparse(backend.url)
            health_url = f"{parsed.scheme}://{parsed.netloc}/health"
            
            # Make health check request
            async with self.session.get(
                health_url,
                timeout=aiohttp.ClientTimeout(total=backend.health_check_timeout)
            ) as response:
                latency_ms = (time.time() - start_time) * 1000
                
                if response.status == 200:
                    data = await response.json()
                    
                    # Update metrics from health response
                    backend.metrics.latency_ms = latency_ms
                    backend.metrics.active_connections = data.get("active_connections", 0)
                    backend.metrics.gpu_available = data.get("gpu_available", False)
                    backend.metrics.models_loaded = data.get("models_loaded", False)
                    backend.metrics.uptime_seconds = data.get("uptime_seconds", 0.0)
                    
                    # Check if really healthy
                    is_healthy = (
                        data.get("status") in ["healthy", "running"] and
                        data.get("models_loaded", False)
                    )
                    
                    if is_healthy:
                        # Reset failure count on success
                        if backend.consecutive_failures > 0:
                            logger.info(f"✅ Backend {backend.name} recovered")
                            if self.on_backend_up:
                                await self.on_backend_up(backend)
                        
                        backend.consecutive_failures = 0
                        backend.status = BackendStatus.HEALTHY
                        backend.last_successful_request = time.time()
                        backend.last_health_check = time.time()
                        
                        # Update success rate
                        total = backend.metrics.total_requests + backend.metrics.error_count
                        if total > 0:
                            backend.metrics.success_rate = backend.metrics.total_requests / total
                        
                        logger.debug(
                            f"✅ {backend.name}: {latency_ms:.0f}ms, "
                            f"{backend.metrics.active_connections} connections"
                        )
                        return True
                    else:
                        # Models not loaded yet
                        backend.status = BackendStatus.INITIALIZING
                        logger.debug(f"⏳ {backend.name}: initializing (models loading)")
                        return False
                
                else:
                    logger.warning(f"⚠️  {backend.name}: HTTP {response.status}")
                    return False
        
        except asyncio.TimeoutError:
            logger.warning(f"⏱️  {backend.name}: Health check timeout")
            return False
        
        except aiohttp.ClientError as e:
            logger.warning(f"❌ {backend.name}: Connection error - {e}")
            return False
        
        except Exception as e:
            logger.error(f"❌ {backend.name}: Health check failed - {e}")
            return False
    
    async def update_backend_status(self, backend: Backend, is_healthy: bool):
        """Update backend status based on health check result"""
        backend.last_health_check = time.time()
        
        if not is_healthy:
            backend.consecutive_failures += 1
            backend.metrics.error_count += 1
            
            if backend.consecutive_failures >= backend.max_failures:
                if backend.status != BackendStatus.UNHEALTHY:
                    logger.error(
                        f"❌ Backend {backend.name} marked as UNHEALTHY "
                        f"({backend.consecutive_failures} failures)"
                    )
                    backend.status = BackendStatus.UNHEALTHY
                    
                    # Trigger callback
                    if self.on_backend_down:
                        await self.on_backend_down(backend)
                    
                    # Trigger failover
                    best = self.get_best_backend()
                    if best and best.name != backend.name:
                        if self.on_failover:
                            await self.on_failover(backend, best)
            else:
                backend.status = BackendStatus.DEGRADED
                logger.warning(
                    f"⚠️  Backend {backend.name} degraded "
                    f"({backend.consecutive_failures}/{backend.max_failures} failures)"
                )
    
    async def monitor_loop(self):
        """Main monitoring loop"""
        logger.info("🔍 Starting backend monitoring...")
        
        # Create session
        self.session = aiohttp.ClientSession()
        
        try:
            while self.monitoring:
                # Check all backends
                for backend in self.backends.values():
                    if not backend.enabled:
                        continue
                    
                    is_healthy = await self.check_backend_health(backend)
                    await self.update_backend_status(backend, is_healthy)
                
                # Log summary
                healthy_count = len(self.get_healthy_backends())
                total_count = sum(1 for b in self.backends.values() if b.enabled)
                logger.info(f"📊 Health check complete: {healthy_count}/{total_count} backends healthy")
                
                # Wait for next check
                await asyncio.sleep(self.check_interval)
        
        finally:
            # Cleanup session
            if self.session:
                await self.session.close()
                self.session = None
    
    async def start(self):
        """Start monitoring"""
        if self.monitoring:
            logger.warning("⚠️  Monitor already running")
            return
        
        self.monitoring = True
        self.monitor_task = asyncio.create_task(self.monitor_loop())
        logger.info("✅ Backend monitoring started")
    
    async def stop(self):
        """Stop monitoring"""
        if not self.monitoring:
            return
        
        logger.info("🛑 Stopping backend monitoring...")
        self.monitoring = False
        
        if self.monitor_task:
            self.monitor_task.cancel()
            try:
                await self.monitor_task
            except asyncio.CancelledError:
                pass
        
        logger.info("✅ Backend monitoring stopped")
    
    def get_status_summary(self) -> Dict:
        """Get summary of all backends"""
        return {
            "total_backends": len(self.backends),
            "enabled_backends": sum(1 for b in self.backends.values() if b.enabled),
            "healthy_backends": len(self.get_healthy_backends()),
            "best_backend": self.get_best_backend().name if self.get_best_backend() else None,
            "backends": [b.to_dict() for b in self.backends.values()],
            "monitoring": self.monitoring
        }


class SmartFailover:
    """
    Smart failover manager with circuit breaker pattern
    """
    
    def __init__(self, monitor: BackendMonitor):
        """
        Initialize smart failover
        
        Args:
            monitor: BackendMonitor instance
        """
        self.monitor = monitor
        self.current_backend: Optional[Backend] = None
        self.failover_history: List[Dict] = []
        self.max_history = 100
        
        logger.info("🔄 Smart failover initialized")
    
    def select_backend(self) -> Optional[Backend]:
        """
        Select the best available backend
        
        Returns:
            Selected backend or None if none available
        """
        # Try to get the best healthy backend
        best = self.monitor.get_best_backend()
        
        if best:
            # Check if we need to failover
            if self.current_backend and self.current_backend.name != best.name:
                self._record_failover(self.current_backend, best, "health_priority")
                logger.info(
                    f"🔄 Failover: {self.current_backend.name} → {best.name} "
                    f"(latency: {best.metrics.latency_ms:.0f}ms)"
                )
            
            self.current_backend = best
            return best
        
        # No healthy backends - try degraded
        degraded = [
            b for b in self.monitor.backends.values()
            if b.enabled and b.status == BackendStatus.DEGRADED
        ]
        
        if degraded:
            fallback = sorted(degraded, key=lambda b: b.priority)[0]
            self._record_failover(self.current_backend, fallback, "degraded_fallback")
            logger.warning(f"⚠️  Using degraded backend: {fallback.name}")
            self.current_backend = fallback
            return fallback
        
        # Last resort: try any enabled backend
        enabled = [b for b in self.monitor.backends.values() if b.enabled]
        if enabled:
            last_resort = sorted(enabled, key=lambda b: b.priority)[0]
            self._record_failover(self.current_backend, last_resort, "last_resort")
            logger.error(f"🆘 Last resort backend: {last_resort.name}")
            self.current_backend = last_resort
            return last_resort
        
        logger.error("❌ No backends available!")
        return None
    
    def _record_failover(self, from_backend: Optional[Backend], to_backend: Backend, reason: str):
        """Record failover event"""
        event = {
            "timestamp": time.time(),
            "from": from_backend.name if from_backend else None,
            "to": to_backend.name,
            "reason": reason,
            "to_latency_ms": to_backend.metrics.latency_ms,
            "to_success_rate": to_backend.metrics.success_rate
        }
        
        self.failover_history.append(event)
        
        # Trim history
        if len(self.failover_history) > self.max_history:
            self.failover_history = self.failover_history[-self.max_history:]
    
    def get_failover_history(self, limit: int = 10) -> List[Dict]:
        """Get recent failover events"""
        return self.failover_history[-limit:]
    
    def get_current_backend(self) -> Optional[Backend]:
        """Get currently selected backend"""
        return self.current_backend


# Example usage
if __name__ == "__main__":
    import asyncio
    
    logging.basicConfig(level=logging.INFO)
    
    async def main():
        # Create monitor
        monitor = BackendMonitor(check_interval=10)
        
        # Add backends
        monitor.add_backend(Backend(
            name="HuggingFace Spaces",
            url="https://yourspace.hf.space",
            backend_type=BackendType.HUGGINGFACE_SPACES,
            priority=1
        ))
        
        monitor.add_backend(Backend(
            name="Google Colab",
            url="https://abc123.ngrok.io",
            backend_type=BackendType.GOOGLE_COLAB,
            priority=2
        ))
        
        # Create failover manager
        failover = SmartFailover(monitor)
        
        # Start monitoring
        await monitor.start()
        
        # Test failover selection
        for i in range(5):
            await asyncio.sleep(15)
            
            backend = failover.select_backend()
            if backend:
                print(f"\n✅ Selected: {backend.name}")
                print(f"   Status: {backend.status.value}")
                print(f"   Latency: {backend.metrics.latency_ms:.0f}ms")
            else:
                print("\n❌ No backend available")
            
            # Print summary
            summary = monitor.get_status_summary()
            print(f"\n📊 Summary: {summary['healthy_backends']}/{summary['total_backends']} healthy")
        
        # Stop monitoring
        await monitor.stop()
    
    asyncio.run(main())
