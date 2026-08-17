"""
Audio Processing Pipeline
Real-time streaming processor for dubbing
"""

from .audio_processor import AudioProcessor
from .streaming_pipeline import StreamingPipeline, PipelineManager
from .audio_buffer import AudioBuffer, SentenceBuffer

__all__ = [
    'AudioProcessor',
    'StreamingPipeline',
    'PipelineManager',
    'AudioBuffer',
    'SentenceBuffer'
]
