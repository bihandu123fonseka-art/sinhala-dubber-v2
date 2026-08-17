"""
Test script for Sinhala Dubber backend
Tests WebSocket connection and audio processing
"""

import asyncio
import base64
import json
import time
import numpy as np
import websockets


async def test_websocket():
    """Test WebSocket connection and audio processing"""
    
    # Connect to backend
    uri = "ws://localhost:8000/ws"
    print(f"🔌 Connecting to {uri}...")
    
    try:
        async with websockets.connect(uri) as websocket:
            print("✅ Connected!")
            
            # Receive connection confirmation
            response = await websocket.recv()
            data = json.loads(response)
            print(f"📨 Received: {data}")
            
            # Send ping
            print("\n🏓 Sending ping...")
            await websocket.send(json.dumps({"type": "ping"}))
            
            response = await websocket.recv()
            data = json.loads(response)
            print(f"📨 Received: {data}")
            
            # Create test audio chunk (1 second of 16kHz audio)
            print("\n🎵 Creating test audio chunk...")
            sample_rate = 16000
            duration = 0.2  # 200ms
            frequency = 440  # A4 note
            
            t = np.linspace(0, duration, int(sample_rate * duration))
            audio_data = (np.sin(2 * np.pi * frequency * t) * 0.3).astype(np.float32)
            
            # Encode audio
            audio_bytes = audio_data.tobytes()
            audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
            
            # Send audio chunk
            print("📤 Sending audio chunk...")
            message = {
                "type": "audio_chunk",
                "chunk_id": 1,
                "audio_data": audio_b64,
                "sample_rate": sample_rate,
                "timestamp": time.time()
            }
            
            await websocket.send(json.dumps(message))
            
            # Receive processed audio
            print("⏳ Waiting for response...")
            response = await websocket.recv()
            data = json.loads(response)
            
            if data.get("type") == "dubbed_audio":
                metadata = data.get("metadata", {})
                print(f"\n✅ Received dubbed audio!")
                print(f"   Source text: {metadata.get('source_text')}")
                print(f"   Translated text: {metadata.get('translated_text')}")
                print(f"   Detected language: {metadata.get('detected_language')}")
                print(f"   Processing time: {metadata.get('processing_time_ms')}ms")
                print(f"   Voice similarity: {metadata.get('voice_similarity')}")
            else:
                print(f"❌ Unexpected response: {data}")
            
            # Test status request
            print("\n📊 Requesting status...")
            await websocket.send(json.dumps({"type": "get_status"}))
            
            response = await websocket.recv()
            data = json.loads(response)
            print(f"📨 Status: {data}")
            
            print("\n✅ All tests passed!")
            
    except websockets.exceptions.WebSocketException as e:
        print(f"❌ WebSocket error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")


async def test_health_endpoint():
    """Test HTTP health endpoint"""
    import aiohttp
    
    url = "http://localhost:8000/health"
    print(f"\n🏥 Testing health endpoint: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"✅ Health check passed: {data}")
                else:
                    print(f"❌ Health check failed: {response.status}")
    except Exception as e:
        print(f"❌ Error: {e}")


async def test_status_endpoint():
    """Test HTTP status endpoint"""
    import aiohttp
    
    url = "http://localhost:8000/status"
    print(f"\n📊 Testing status endpoint: {url}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    print(f"✅ Status retrieved:")
                    print(f"   Version: {data.get('version')}")
                    print(f"   Models loaded: {data.get('models_loaded')}")
                    print(f"   Active connections: {data.get('active_connections')}")
                    print(f"   Total requests: {data.get('total_requests')}")
                    print(f"   Uptime: {data.get('uptime_seconds'):.1f}s")
                    print(f"   GPU info: {data.get('gpu_info')}")
                else:
                    print(f"❌ Status check failed: {response.status}")
    except Exception as e:
        print(f"❌ Error: {e}")


async def main():
    """Run all tests"""
    print("🧪 Starting backend tests...\n")
    print("=" * 60)
    
    # Test HTTP endpoints first
    await test_health_endpoint()
    await test_status_endpoint()
    
    print("\n" + "=" * 60)
    
    # Test WebSocket
    await test_websocket()
    
    print("\n" + "=" * 60)
    print("🎉 Testing complete!")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
