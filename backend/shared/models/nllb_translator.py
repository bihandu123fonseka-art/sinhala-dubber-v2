"""
NLLB Translation Model
Handles multilingual to Sinhala translation using Meta's NLLB-200
"""

import logging
import time
from typing import Dict, List, Optional

import torch
from transformers import (
    AutoTokenizer,
    AutoModelForSeq2SeqLM,
    pipeline
)

from .translation_optimizer import TranslationOptimizer

logger = logging.getLogger(__name__)


class NLLBTranslator:
    """
    NLLB-200 translator for multilingual to Sinhala translation
    """
    
    # Language code mapping (ISO 639-3 to NLLB codes)
    LANG_CODE_MAP = {
        "en": "eng_Latn",
        "es": "spa_Latn",
        "fr": "fra_Latn",
        "de": "deu_Latn",
        "it": "ita_Latn",
        "pt": "por_Latn",
        "ru": "rus_Cyrl",
        "zh": "zho_Hans",
        "ja": "jpn_Jpan",
        "ko": "kor_Hang",
        "ar": "arb_Arab",
        "hi": "hin_Deva",
        "ta": "tam_Taml",
        "te": "tel_Telu",
        "si": "sin_Sinh",  # Sinhala
        # Add more as needed
    }
    
    TARGET_LANG = "sin_Sinh"  # Sinhala
    
    def __init__(
        self,
        model_name: str = "facebook/nllb-200-3.3B",
        device: str = "cuda",
        max_length: int = 200,
        num_beams: int = 5,
        use_optimizer: bool = True,
        engine: str = "onnx"
    ):
        """
        Initialize NLLB translator

        Args:
            model_name: Model identifier (nllb-200-3.3B, nllb-200-distilled-600M)
            device: Device to use (cuda or cpu)
            max_length: Maximum translation length
            num_beams: Beam search size for better quality
            use_optimizer: Whether to use translation optimizer
            engine: Inference engine ("onnx" via optimum/ONNX Runtime for CPU
                    speedups, "torch" for transformers)
        """
        self.model_name = model_name
        self.device = device
        self.max_length = max_length
        self.num_beams = num_beams
        self.engine = engine

        self.model = None
        self.ort_model = None
        self.tokenizer = None
        self.pipeline = None
        self.loaded = False

        # Initialize translation optimizer
        self.use_optimizer = use_optimizer
        if use_optimizer:
            self.optimizer = TranslationOptimizer(cache_size=10000)
            logger.info("✅ Translation optimizer enabled")
        else:
            self.optimizer = None

        logger.info(f"Initializing NLLB translator: {model_name} (engine={engine})")
    
    def load(self) -> bool:
        """
        Load the NLLB model into memory
        
        Returns:
            True if successful, False otherwise
        """
        try:
            start_time = time.time()
            logger.info(f"Loading NLLB model '{self.model_name}' on {self.device}...")
            
            # Check device
            if self.device == "cuda" and not torch.cuda.is_available():
                logger.warning("CUDA not available, falling back to CPU")
                self.device = "cpu"
            
            # Load tokenizer
            logger.info("Loading tokenizer...")
            self.tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                use_fast=True,
                src_lang="eng_Latn"  # Default source
            )

            # Prefer ONNX Runtime on CPU: 2-4x faster for this model.
            # The first load exports the model (cached afterwards).
            if self.engine == "onnx" and self.device == "cpu":
                try:
                    from optimum.onnxruntime import ORTModelForSeq2SeqLM

                    logger.info("Loading ONNX model (first time = one-time export)...")
                    self.ort_model = ORTModelForSeq2SeqLM.from_pretrained(
                        self.model_name,
                        export=True,
                        use_cache=True
                    )
                    logger.info("✅ ONNX model loaded")
                    self.loaded = True
                    load_time = time.time() - start_time
                    logger.info(f"✅ NLLB (ONNX) model loaded in {load_time:.2f}s")
                    return True
                except Exception as e:
                    logger.warning(f"ONNX load failed ({e}), falling back to torch")

            # Load model (transformers)
            logger.info("Loading model weights...")
            self.model = AutoModelForSeq2SeqLM.from_pretrained(
                self.model_name,
                torch_dtype=torch.float16 if self.device == "cuda" else torch.float32,
                low_cpu_mem_usage=True
            )
            
            # Move to device
            self.model = self.model.to(self.device)
            
            # Set to eval mode
            self.model.eval()
            
            # Create pipeline for easier use (non-fatal: translate() uses the
            # model directly, so a pipeline failure must not block loading)
            try:
                self.pipeline = pipeline(
                    "translation",
                    model=self.model,
                    tokenizer=self.tokenizer,
                    device=0 if self.device == "cuda" else -1,
                    max_length=self.max_length,
                    num_beams=self.num_beams
                )
            except Exception as e:
                logger.warning(f"Pipeline creation failed (continuing without it): {e}")
                self.pipeline = None
            
            self.loaded = True
            load_time = time.time() - start_time
            
            logger.info(f"✅ NLLB model loaded in {load_time:.2f}s")
            
            # Log GPU memory
            if self.device == "cuda":
                memory_used = torch.cuda.memory_allocated() / 1e9
                logger.info(f"GPU memory used: {memory_used:.2f}GB")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load NLLB model: {e}")
            self.loaded = False
            return False
    
    def translate(
        self,
        text: str,
        source_lang: str = "en",
        target_lang: str = "si",
        context: Optional[List[str]] = None
    ) -> Dict:
        """
        Translate text to Sinhala with quality optimization
        
        Args:
            text: Input text to translate
            source_lang: Source language code (ISO 639-1)
            target_lang: Target language code (always 'si' for Sinhala)
            context: Previous sentences for context-aware translation
        
        Returns:
            Dictionary with:
            - translated_text: Translated text in Sinhala
            - source_lang: Source language code
            - confidence: Translation confidence score
            - processing_time: Time taken
            - cache_hit: Whether result was from cache (if optimizer enabled)
            - grammar_optimized: Whether grammar was optimized (if optimizer enabled)
        """
        if not self.loaded or (self.model is None and self.ort_model is None):
            raise RuntimeError("Model not loaded. Call load() first.")
        
        if not text or not text.strip():
            return {
                "translated_text": "",
                "source_lang": source_lang,
                "confidence": 0.0,
                "processing_time": 0.0
            }
        
        start_time = time.time()
        
        # Check optimizer cache first
        if self.optimizer:
            src_lang_code = self.LANG_CODE_MAP.get(source_lang, source_lang)
            cached_translation = self.optimizer.cache.get(text, src_lang_code, self.TARGET_LANG)
            if cached_translation:
                processing_time = time.time() - start_time
                logger.debug(f"✅ Cache hit for: {text[:50]}...")
                return {
                    "translated_text": cached_translation,
                    "source_lang": source_lang,
                    "target_lang": "si",
                    "confidence": 1.0,
                    "processing_time": processing_time,
                    "cache_hit": True,
                    "grammar_optimized": False
                }
        
        try:
            # Map language codes
            src_lang_code = self.LANG_CODE_MAP.get(source_lang, "eng_Latn")
            tgt_lang_code = self.TARGET_LANG
            
            # Add context if provided (for better grammar)
            if context:
                # Limit context to last 2 sentences
                context_text = " ".join(context[-2:])
                full_text = f"{context_text} {text}"
            else:
                full_text = text
            
            # Set source language in tokenizer
            self.tokenizer.src_lang = src_lang_code
            
            # Tokenize
            inputs = self.tokenizer(
                full_text,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=self.max_length
            ).to(self.device)
            
            # Generate translation
            if self.ort_model is not None:
                translated_tokens = self.ort_model.generate(
                    **inputs,
                    forced_bos_token_id=self.tokenizer.lang_code_to_id[tgt_lang_code],
                    max_length=self.max_length,
                    num_beams=self.num_beams,
                    early_stopping=True
                )
                translated_text = self.tokenizer.batch_decode(
                    translated_tokens,
                    skip_special_tokens=True
                )[0]
                confidence = 0.85
            else:
                with torch.no_grad():
                    translated_tokens = self.model.generate(
                        **inputs,
                        forced_bos_token_id=self.tokenizer.lang_code_to_id[tgt_lang_code],
                        max_length=self.max_length,
                        num_beams=self.num_beams,
                        early_stopping=True,
                        num_return_sequences=1,
                        output_scores=True,
                        return_dict_in_generate=True
                    )

                # Decode
                translated_text = self.tokenizer.batch_decode(
                    translated_tokens.sequences,
                    skip_special_tokens=True
                )[0]

                # Calculate confidence (average of token scores)
                if hasattr(translated_tokens, 'sequences_scores'):
                    # Use sequence score if available
                    confidence = float(torch.exp(translated_tokens.sequences_scores[0]))
                else:
                    # Default confidence
                    confidence = 0.85
            
            # Apply optimizer
            grammar_optimized = False
            if self.optimizer:
                optimized_text, opt_metadata = self.optimizer.optimize_translation(
                    text, translated_text.strip(), src_lang_code, tgt_lang_code, context
                )
                translated_text = optimized_text
                grammar_optimized = opt_metadata.get("grammar_optimized", False)
            
            processing_time = time.time() - start_time
            
            logger.debug(
                f"Translated '{text[:50]}...' to '{translated_text[:50]}...' "
                f"in {processing_time:.3f}s"
            )
            
            return {
                "translated_text": translated_text.strip(),
                "source_lang": source_lang,
                "target_lang": "si",
                "confidence": min(confidence, 1.0),
                "processing_time": processing_time,
                "cache_hit": False,
                "grammar_optimized": grammar_optimized
            }
            
        except Exception as e:
            logger.error(f"❌ Translation error: {e}")
            return {
                "translated_text": text,  # Return original on error
                "source_lang": source_lang,
                "target_lang": "si",
                "confidence": 0.0,
                "error": str(e),
                "processing_time": time.time() - start_time,
                "cache_hit": False,
                "grammar_optimized": False
            }
    
    def translate_batch(
        self,
        texts: List[str],
        source_lang: str = "en"
    ) -> List[Dict]:
        """
        Translate multiple texts in a batch (more efficient)
        
        Args:
            texts: List of texts to translate
            source_lang: Source language code
        
        Returns:
            List of translation results
        """
        if not texts:
            return []
        
        try:
            # Map language code
            src_lang_code = self.LANG_CODE_MAP.get(source_lang, "eng_Latn")
            tgt_lang_code = self.TARGET_LANG
            
            # Set source language
            self.tokenizer.src_lang = src_lang_code
            
            # Tokenize all texts
            inputs = self.tokenizer(
                texts,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=self.max_length
            ).to(self.device)
            
            # Generate translations
            with torch.no_grad():
                translated_tokens = self.model.generate(
                    **inputs,
                    forced_bos_token_id=self.tokenizer.lang_code_to_id[tgt_lang_code],
                    max_length=self.max_length,
                    num_beams=self.num_beams,
                    early_stopping=True
                )
            
            # Decode all
            translated_texts = self.tokenizer.batch_decode(
                translated_tokens,
                skip_special_tokens=True
            )
            
            # Format results
            results = []
            for original, translated in zip(texts, translated_texts):
                results.append({
                    "translated_text": translated.strip(),
                    "source_lang": source_lang,
                    "target_lang": "si",
                    "confidence": 0.85  # Default for batch
                })
            
            return results
            
        except Exception as e:
            logger.error(f"❌ Batch translation error: {e}")
            # Return originals on error
            return [
                {
                    "translated_text": text,
                    "source_lang": source_lang,
                    "target_lang": "si",
                    "confidence": 0.0,
                    "error": str(e)
                }
                for text in texts
            ]
    
    def unload(self):
        """Unload model from memory"""
        if self.model is not None:
            del self.model
            self.model = None

        if self.ort_model is not None:
            del self.ort_model
            self.ort_model = None

        if self.tokenizer is not None:
            del self.tokenizer
            self.tokenizer = None
        
        if self.pipeline is not None:
            del self.pipeline
            self.pipeline = None
        
        self.loaded = False
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        logger.info("NLLB model unloaded")
    
    def get_optimizer_stats(self) -> Optional[Dict]:
        """Get translation optimizer statistics"""
        if self.optimizer:
            return self.optimizer.get_stats()
        return None
    
    def clear_cache(self):
        """Clear translation cache"""
        if self.optimizer:
            self.optimizer.clear_cache()
    
    def __del__(self):
        """Cleanup on deletion"""
        self.unload()
