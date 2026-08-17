"""
Audio Buffer Manager
Handles buffering and synchronization of audio chunks
"""

import logging
import time
from collections import deque
from typing import Dict, Optional, List
import numpy as np

logger = logging.getLogger(__name__)


class AudioBuffer:
    """
    Manages audio buffering for smooth streaming
    Handles both input and output audio chunks
    """
    
    def __init__(
        self,
        buffer_size: int = 10,
        sample_rate: int = 16000,
        chunk_duration_ms: int = 200
    ):
        """
        Initialize audio buffer
        
        Args:
            buffer_size: Maximum number of chunks to buffer
            sample_rate: Audio sample rate
            chunk_duration_ms: Duration of each chunk in milliseconds
        """
        self.buffer_size = buffer_size
        self.sample_rate = sample_rate
        self.chunk_duration_ms = chunk_duration_ms
        self.chunk_samples = int(sample_rate * chunk_duration_ms / 1000)
        
        # Input buffer (raw audio chunks)
        self.input_buffer: deque = deque(maxlen=buffer_size)
        
        # Output buffer (processed audio chunks)
        self.output_buffer: deque = deque(maxlen=buffer_size)
        
        # Metadata buffer
        self.metadata_buffer: Dict[int, Dict] = {}
        
        # Timing
        self.last_input_time = time.time()
        self.last_output_time = time.time()
        
        # Statistics
        self.total_input_chunks = 0
        self.total_output_chunks = 0
        self.dropped_chunks = 0
        
        logger.info(
            f"AudioBuffer initialized: {buffer_size} chunks, "
            f"{sample_rate}Hz, {chunk_duration_ms}ms chunks"
        )
    
    def add_input(self, chunk_id: int, audio_data: np.ndarray, metadata: Optional[Dict] = None):
        """
        Add audio chunk to input buffer
        
        Args:
            chunk_id: Unique chunk identifier
            audio_data: Audio data as numpy array
            metadata: Optional metadata about the chunk
        """
        if len(self.input_buffer) >= self.buffer_size:
            self.dropped_chunks += 1
            logger.warning(f"Input buffer full, dropping chunk {chunk_id}")
            return
        
        chunk = {
            "chunk_id": chunk_id,
            "audio": audio_data,
            "timestamp": time.time(),
            "metadata": metadata or {}
        }
        
        self.input_buffer.append(chunk)
        self.total_input_chunks += 1
        self.last_input_time = time.time()
        
        logger.debug(f"Added input chunk {chunk_id} (buffer: {len(self.input_buffer)}/{self.buffer_size})")
    
    def get_input(self) -> Optional[Dict]:
        """
        Get next chunk from input buffer
        
        Returns:
            Chunk dictionary or None if buffer is empty
        """
        if not self.input_buffer:
            return None
        
        return self.input_buffer.popleft()
    
    def add_output(self, chunk_id: int, audio_data: np.ndarray, metadata: Dict):
        """
        Add processed audio chunk to output buffer
        
        Args:
            chunk_id: Chunk identifier matching input
            audio_data: Processed audio data
            metadata: Processing metadata (transcription, translation, etc.)
        """
        if len(self.output_buffer) >= self.buffer_size:
            self.dropped_chunks += 1
            logger.warning(f"Output buffer full, dropping chunk {chunk_id}")
            return
        
        chunk = {
            "chunk_id": chunk_id,
            "audio": audio_data,
            "timestamp": time.time(),
            "metadata": metadata
        }
        
        self.output_buffer.append(chunk)
        self.metadata_buffer[chunk_id] = metadata
        self.total_output_chunks += 1
        self.last_output_time = time.time()
        
        logger.debug(f"Added output chunk {chunk_id} (buffer: {len(self.output_buffer)}/{self.buffer_size})")
    
    def get_output(self) -> Optional[Dict]:
        """
        Get next processed chunk from output buffer
        
        Returns:
            Processed chunk dictionary or None if buffer is empty
        """
        if not self.output_buffer:
            return None
        
        chunk = self.output_buffer.popleft()
        
        # Clean up old metadata
        chunk_id = chunk["chunk_id"]
        if chunk_id in self.metadata_buffer:
            del self.metadata_buffer[chunk_id]
        
        return chunk
    
    def get_metadata(self, chunk_id: int) -> Optional[Dict]:
        """Get metadata for a specific chunk"""
        return self.metadata_buffer.get(chunk_id)
    
    def peek_input(self) -> Optional[Dict]:
        """Peek at next input chunk without removing it"""
        if not self.input_buffer:
            return None
        return self.input_buffer[0]
    
    def peek_output(self) -> Optional[Dict]:
        """Peek at next output chunk without removing it"""
        if not self.output_buffer:
            return None
        return self.output_buffer[0]
    
    def input_available(self) -> bool:
        """Check if input buffer has data"""
        return len(self.input_buffer) > 0
    
    def output_available(self) -> bool:
        """Check if output buffer has data"""
        return len(self.output_buffer) > 0
    
    def get_input_latency(self) -> float:
        """
        Calculate input latency
        
        Returns:
            Latency in seconds since last input
        """
        return time.time() - self.last_input_time
    
    def get_output_latency(self) -> float:
        """
        Calculate output latency
        
        Returns:
            Latency in seconds since last output
        """
        return time.time() - self.last_output_time
    
    def get_buffer_levels(self) -> Dict:
        """
        Get current buffer levels
        
        Returns:
            Dictionary with buffer statistics
        """
        return {
            "input_level": len(self.input_buffer),
            "output_level": len(self.output_buffer),
            "input_capacity": self.buffer_size,
            "output_capacity": self.buffer_size,
            "input_utilization": len(self.input_buffer) / self.buffer_size,
            "output_utilization": len(self.output_buffer) / self.buffer_size
        }
    
    def get_statistics(self) -> Dict:
        """
        Get buffer statistics
        
        Returns:
            Dictionary with statistics
        """
        return {
            "total_input_chunks": self.total_input_chunks,
            "total_output_chunks": self.total_output_chunks,
            "dropped_chunks": self.dropped_chunks,
            "input_latency_s": self.get_input_latency(),
            "output_latency_s": self.get_output_latency(),
            "buffer_levels": self.get_buffer_levels()
        }
    
    def clear(self):
        """Clear all buffers"""
        self.input_buffer.clear()
        self.output_buffer.clear()
        self.metadata_buffer.clear()
        
        logger.info("Buffers cleared")
    
    def reset_statistics(self):
        """Reset statistics counters"""
        self.total_input_chunks = 0
        self.total_output_chunks = 0
        self.dropped_chunks = 0
        
        logger.info("Statistics reset")


class SentenceBuffer:
    """
    Buffers text for sentence-level processing
    Improves translation quality by providing context
    """
    
    def __init__(self, max_sentences: int = 3):
        """
        Initialize sentence buffer
        
        Args:
            max_sentences: Maximum number of sentences to keep
        """
        self.max_sentences = max_sentences
        self.sentences: deque = deque(maxlen=max_sentences)
        self.current_text = ""
    
    def add_text(self, text: str):
        """Add text to buffer"""
        self.current_text += " " + text
        self.current_text = self.current_text.strip()
    
    def get_sentences(self) -> List[str]:
        """
        Get complete sentences from buffer
        
        Returns:
            List of complete sentences
        """
        # Simple sentence splitting (can be improved with NLP)
        import re
        
        # Split on sentence boundaries
        sentences = re.split(r'[.!?]+', self.current_text)
        
        complete_sentences = []
        for sentence in sentences[:-1]:  # Exclude last (might be incomplete)
            sentence = sentence.strip()
            if sentence:
                complete_sentences.append(sentence)
                self.sentences.append(sentence)
        
        # Keep incomplete sentence
        if sentences:
            self.current_text = sentences[-1].strip()
        
        return complete_sentences
    
    def get_context(self, n: int = 2) -> List[str]:
        """
        Get last n sentences for context
        
        Args:
            n: Number of sentences
        
        Returns:
            List of recent sentences
        """
        return list(self.sentences)[-n:]
    
    def clear(self):
        """Clear buffer"""
        self.sentences.clear()
        self.current_text = ""
