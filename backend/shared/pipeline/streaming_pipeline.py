"""
Streaming Pipeline
Coordinates real-time audio processing with buffering
"""

import asyncio
import logging
import time
from typing import Dict, Optional, Callable

import numpy as np

from .audio_processor import AudioProcessor
from .audio_buffer import AudioBuffer, SentenceBuffer

logger = logging.getLogger(__name__)


class StreamingPipeline:
    """
    Manages real-time streaming audio processing
    Coordinates input buffering, processing, and output buffering
    """
    
    def __init__(
        self,
        audio_processor: AudioProcessor,
        config: Dict,
        on_chunk_processed: Optional[Callable] = None
    ):
        """
        Initialize streaming pipeline
        
        Args:
            audio_processor: Initialized audio processor
            config: Configuration dictionary
            on_chunk_processed: Callback for when chunk is processed
        """
        self.audio_processor = audio_processor
        self.config = config
        self.on_chunk_processed = on_chunk_processed
        
        # Buffers
        buffer_size = config.get("performance", {}).get("buffer_size", 10)
        sample_rate = config.get("audio", {}).get("sample_rate", 16000)
        chunk_duration_ms = config.get("audio", {}).get("chunk_duration_ms", 200)
        
        self.audio_buffer = AudioBuffer(
            buffer_size=buffer_size,
            sample_rate=sample_rate,
            chunk_duration_ms=chunk_duration_ms
        )
        
        self.sentence_buffer = SentenceBuffer(max_sentences=3)

        # Windowed processing state: chunks accumulate into ~2s windows so
        # STT/translation/TTS run on real speech instead of 200ms slices.
        self.window_seconds = float(
            config.get("audio", {}).get("window_seconds", 2.0)
        )
        self.min_flush_seconds = 0.5  # flush tail after a short silence
        self._pending_chunks = []
        self._pending_samples = 0
        self._voice_features = None  # cached once per connection

        # State
        self.is_processing = False
        self.processing_task: Optional[asyncio.Task] = None

        # Statistics
        self.chunks_received = 0
        self.chunks_processed = 0
        self.chunks_sent = 0
        self.total_latency = 0.0
        self.start_time = time.time()

        logger.info("StreamingPipeline initialized")

    @property
    def pending_seconds(self) -> float:
        """Duration of accumulated (not yet processed) audio."""
        sample_rate = self.config.get("audio", {}).get("sample_rate", 16000)
        return self._pending_samples / sample_rate
    
    async def start(self):
        """Start the processing pipeline"""
        if self.is_processing:
            logger.warning("Pipeline already running")
            return
        
        self.is_processing = True
        self.processing_task = asyncio.create_task(self._processing_loop())
        
        logger.info("Pipeline started")
    
    async def stop(self):
        """Stop the processing pipeline"""
        if not self.is_processing:
            return

        self.is_processing = False

        if self.processing_task:
            self.processing_task.cancel()
            try:
                await self.processing_task
            except asyncio.CancelledError:
                pass

        # Best-effort flush of the final partial window
        try:
            await self.flush_pending()
        except Exception:
            pass

        logger.info("Pipeline stopped")
    
    async def add_audio_chunk(
        self,
        chunk_id: int,
        audio_data: np.ndarray,
        sample_rate: int = 16000,
        metadata: Optional[Dict] = None
    ):
        """
        Add audio chunk to processing queue
        
        Args:
            chunk_id: Unique chunk identifier
            audio_data: Audio data as numpy array
            sample_rate: Sample rate
            metadata: Optional metadata
        """
        self.chunks_received += 1
        
        self.audio_buffer.add_input(
            chunk_id=chunk_id,
            audio_data=audio_data,
            metadata=metadata or {"sample_rate": sample_rate}
        )
        
        logger.debug(f"Received chunk {chunk_id}")
    
    async def _processing_loop(self):
        """
        Main processing loop

        Accumulates input chunks into ~window_seconds of audio, then runs
        the STT -> translate -> TTS chain once per window. This keeps the
        pipeline real-time capable on CPU (per-200ms processing was far
        too slow and produced meaningless transcriptions).
        """
        logger.info("Processing loop started")

        try:
            empty_since: Optional[float] = None

            while self.is_processing:
                if self.audio_buffer.input_available():
                    chunk = self.audio_buffer.get_input()
                    if chunk:
                        self._pending_chunks.append(chunk)
                        self._pending_samples += len(chunk["audio"])
                    empty_since = None
                    continue

                # No input right now: flush when the window is full, or when
                # a short silence marks the end of a sentence/stream.
                should_flush = self._pending_samples > 0 and (
                    self.pending_seconds >= self.window_seconds
                    or (
                        empty_since is not None
                        and time.time() - empty_since > 0.4
                        and self.pending_seconds >= self.min_flush_seconds
                    )
                )
                if should_flush:
                    await self._process_window()
                    empty_since = None
                    continue

                if empty_since is None:
                    empty_since = time.time()
                await asyncio.sleep(0.01)

        except asyncio.CancelledError:
            logger.info("Processing loop cancelled")
        except Exception as e:
            logger.error(f"Processing loop error: {e}", exc_info=True)
        finally:
            logger.info("Processing loop stopped")

    async def _process_window(self) -> None:
        """Process one accumulated window of audio."""
        if not self._pending_chunks:
            return

        chunks = self._pending_chunks
        self._pending_chunks = []
        self._pending_samples = 0

        chunk_id = chunks[0]["chunk_id"]
        sample_rate = chunks[0]["metadata"].get("sample_rate", 16000)
        audio = np.concatenate([c["audio"] for c in chunks]).astype(np.float32)

        process_start = time.time()

        try:
            result = await self.audio_processor.process_chunk(
                audio_data=audio,
                sample_rate=sample_rate,
                chunk_id=chunk_id,
                voice_features=self._voice_features
            )

            process_time = time.time() - process_start
            self.total_latency += process_time
            self.chunks_processed += 1

            # Cache speaker voice features after the first window; the
            # speaker doesn't change mid-video, so we never re-extract.
            if self._voice_features is None and result.get("voice_features"):
                self._voice_features = result["voice_features"]

            # Add to output buffer
            self.audio_buffer.add_output(
                chunk_id=chunk_id,
                audio_data=result["dubbed_audio"],
                metadata={
                    "transcription": result["transcription"],
                    "translation": result["translation"],
                    "detected_language": result["detected_language"],
                    "confidence": result["confidence"],
                    "voice_similarity": result["voice_similarity"],
                    "processing_time_ms": process_time * 1000,
                    "sample_rate": result["sample_rate"],
                    "window_seconds": len(audio) / sample_rate
                }
            )

            # Call callback if provided
            if self.on_chunk_processed:
                await self.on_chunk_processed(chunk_id, result)

            logger.debug(
                f"Processed window {chunk_id} ({len(audio)/sample_rate:.2f}s "
                f"audio) in {process_time:.3f}s"
            )

        except Exception as e:
            logger.error(f"Error processing window {chunk_id}: {e}", exc_info=True)

            # Add error chunk to output
            self.audio_buffer.add_output(
                chunk_id=chunk_id,
                audio_data=audio,  # Return original on error
                metadata={
                    "transcription": "",
                    "translation": "",
                    "detected_language": "unknown",
                    "confidence": 0.0,
                    "error": str(e),
                    "sample_rate": sample_rate
                }
            )

    async def flush_pending(self) -> None:
        """Flush any accumulated (unprocessed) audio. Best-effort on stop."""
        if self._pending_chunks and self.pending_seconds >= self.min_flush_seconds:
            await self._process_window()
    
    async def get_processed_chunk(self) -> Optional[Dict]:
        """
        Get next processed chunk from output buffer
        
        Returns:
            Processed chunk or None if buffer is empty
        """
        chunk = self.audio_buffer.get_output()
        
        if chunk:
            self.chunks_sent += 1
            return chunk
        
        return None
    
    def has_output(self) -> bool:
        """Check if output is available"""
        return self.audio_buffer.output_available()
    
    def get_average_latency(self) -> float:
        """
        Calculate average processing latency
        
        Returns:
            Average latency in seconds
        """
        if self.chunks_processed == 0:
            return 0.0
        
        return self.total_latency / self.chunks_processed
    
    def get_throughput(self) -> float:
        """
        Calculate processing throughput
        
        Returns:
            Chunks per second
        """
        uptime = time.time() - self.start_time
        if uptime == 0:
            return 0.0
        
        return self.chunks_processed / uptime
    
    def get_statistics(self) -> Dict:
        """
        Get pipeline statistics
        
        Returns:
            Dictionary with statistics
        """
        uptime = time.time() - self.start_time
        
        return {
            "is_processing": self.is_processing,
            "uptime_seconds": uptime,
            "chunks_received": self.chunks_received,
            "chunks_processed": self.chunks_processed,
            "chunks_sent": self.chunks_sent,
            "chunks_pending": self.chunks_received - self.chunks_processed,
            "average_latency_ms": self.get_average_latency() * 1000,
            "throughput_chunks_per_sec": self.get_throughput(),
            "buffer_stats": self.audio_buffer.get_statistics(),
            "processor_stats": self.audio_processor.get_statistics()
        }
    
    def reset_statistics(self):
        """Reset all statistics"""
        self.chunks_received = 0
        self.chunks_processed = 0
        self.chunks_sent = 0
        self.total_latency = 0.0
        self.start_time = time.time()
        
        self.audio_buffer.reset_statistics()
        
        logger.info("Statistics reset")
    
    def clear_buffers(self):
        """Clear all buffers"""
        self.audio_buffer.clear()
        self.sentence_buffer.clear()
        self.audio_processor.clear_context()
        
        logger.info("Buffers cleared")
    
    async def __aenter__(self):
        """Context manager entry"""
        await self.start()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        await self.stop()


class PipelineManager:
    """
    Manages multiple streaming pipelines (one per connection)
    """
    
    def __init__(self):
        """Initialize pipeline manager"""
        self.pipelines: Dict[str, StreamingPipeline] = {}
        
        logger.info("PipelineManager initialized")
    
    async def create_pipeline(
        self,
        connection_id: str,
        audio_processor: AudioProcessor,
        config: Dict,
        on_chunk_processed: Optional[Callable] = None
    ) -> StreamingPipeline:
        """
        Create a new pipeline for a connection
        
        Args:
            connection_id: Unique connection identifier
            audio_processor: Audio processor instance
            config: Configuration
            on_chunk_processed: Processing callback
        
        Returns:
            StreamingPipeline instance
        """
        if connection_id in self.pipelines:
            logger.warning(f"Pipeline for {connection_id} already exists")
            return self.pipelines[connection_id]
        
        pipeline = StreamingPipeline(
            audio_processor=audio_processor,
            config=config,
            on_chunk_processed=on_chunk_processed
        )
        
        await pipeline.start()
        
        self.pipelines[connection_id] = pipeline
        
        logger.info(f"Created pipeline for connection {connection_id}")
        
        return pipeline
    
    async def remove_pipeline(self, connection_id: str):
        """
        Remove and stop a pipeline
        
        Args:
            connection_id: Connection identifier
        """
        if connection_id not in self.pipelines:
            logger.warning(f"Pipeline for {connection_id} not found")
            return
        
        pipeline = self.pipelines[connection_id]
        await pipeline.stop()
        
        del self.pipelines[connection_id]
        
        logger.info(f"Removed pipeline for connection {connection_id}")
    
    def get_pipeline(self, connection_id: str) -> Optional[StreamingPipeline]:
        """Get pipeline for a connection"""
        return self.pipelines.get(connection_id)
    
    async def stop_all(self):
        """Stop all pipelines"""
        logger.info(f"Stopping {len(self.pipelines)} pipelines...")
        
        for connection_id in list(self.pipelines.keys()):
            await self.remove_pipeline(connection_id)
        
        logger.info("All pipelines stopped")
    
    def get_statistics(self) -> Dict:
        """Get statistics for all pipelines"""
        return {
            "active_pipelines": len(self.pipelines),
            "pipelines": {
                conn_id: pipeline.get_statistics()
                for conn_id, pipeline in self.pipelines.items()
            }
        }
