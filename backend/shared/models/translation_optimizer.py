"""
Translation Quality Optimizer
Improves translation quality through grammar checking, context optimization, and caching
"""

import hashlib
import logging
import re
from typing import Dict, List, Optional, Tuple
from collections import OrderedDict

logger = logging.getLogger(__name__)


class TranslationCache:
    """
    LRU cache for translations with persistence support
    """
    
    def __init__(self, max_size: int = 10000):
        """
        Initialize translation cache
        
        Args:
            max_size: Maximum number of cached translations
        """
        self.cache = OrderedDict()
        self.max_size = max_size
        self.hits = 0
        self.misses = 0
        
    def get(self, text: str, source_lang: str = "auto", target_lang: str = "sin_Sinh") -> Optional[str]:
        """
        Get cached translation
        
        Args:
            text: Source text
            source_lang: Source language code
            target_lang: Target language code
            
        Returns:
            Cached translation or None
        """
        cache_key = self._make_key(text, source_lang, target_lang)
        
        if cache_key in self.cache:
            # Move to end (most recently used)
            self.cache.move_to_end(cache_key)
            self.hits += 1
            return self.cache[cache_key]
        
        self.misses += 1
        return None
    
    def put(self, text: str, translation: str, source_lang: str = "auto", target_lang: str = "sin_Sinh"):
        """
        Store translation in cache
        
        Args:
            text: Source text
            translation: Translated text
            source_lang: Source language code
            target_lang: Target language code
        """
        cache_key = self._make_key(text, source_lang, target_lang)
        
        # Add to cache
        self.cache[cache_key] = translation
        self.cache.move_to_end(cache_key)
        
        # Evict oldest if over limit
        if len(self.cache) > self.max_size:
            self.cache.popitem(last=False)
    
    def _make_key(self, text: str, source_lang: str, target_lang: str) -> str:
        """Generate cache key"""
        key_string = f"{source_lang}:{target_lang}:{text}"
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def get_stats(self) -> Dict:
        """Get cache statistics"""
        total_requests = self.hits + self.misses
        hit_rate = self.hits / max(1, total_requests)
        
        return {
            "size": len(self.cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": round(hit_rate, 3),
            "memory_usage_mb": round(self._estimate_memory() / (1024 * 1024), 2)
        }
    
    def _estimate_memory(self) -> int:
        """Estimate memory usage in bytes"""
        # Rough estimate: 64 bytes per key + string lengths
        memory = 0
        for key, value in self.cache.items():
            memory += 64 + len(key) + len(value)
        return memory
    
    def clear(self):
        """Clear all cached translations"""
        self.cache.clear()
        self.hits = 0
        self.misses = 0


class GrammarOptimizer:
    """
    Optimizes Sinhala grammar and sentence structure
    """
    
    # Common Sinhala grammar patterns
    SINHALA_PATTERNS = {
        # Verb endings
        'present': ['යි', 'නවා', 'ගනිති'],
        'past': ['යා', 'ලා', 'උවා'],
        'future': ['ගනු', 'මු', 'නු'],
        
        # Question markers
        'question': ['ද', 'නේද', 'වද'],
        
        # Plural markers
        'plural': ['ලා', 'යෝ', 'න්'],
    }
    
    def __init__(self):
        """Initialize grammar optimizer"""
        self.corrections_made = 0
        
    def optimize(self, text: str, context: Optional[List[str]] = None) -> str:
        """
        Optimize Sinhala grammar
        
        Args:
            text: Translated Sinhala text
            context: Previous sentences for context
            
        Returns:
            Optimized text
        """
        if not text:
            return text
        
        original_text = text
        
        # Apply optimizations
        text = self._fix_spacing(text)
        text = self._fix_punctuation(text)
        text = self._fix_word_order(text)
        text = self._apply_context(text, context)
        
        if text != original_text:
            self.corrections_made += 1
            logger.debug(f"Grammar optimization: '{original_text}' -> '{text}'")
        
        return text
    
    def _fix_spacing(self, text: str) -> str:
        """Fix spacing issues"""
        # Remove extra spaces
        text = re.sub(r'\s+', ' ', text)
        
        # Fix spacing around punctuation
        text = re.sub(r'\s+([.,!?;:])', r'\1', text)
        text = re.sub(r'([.,!?;:])\s*', r'\1 ', text)
        
        return text.strip()
    
    def _fix_punctuation(self, text: str) -> str:
        """Ensure proper punctuation"""
        # Add period if missing
        if text and not text[-1] in '.!?':
            text += '.'
        
        # Fix multiple punctuation
        text = re.sub(r'([.!?]){2,}', r'\1', text)
        
        return text
    
    def _fix_word_order(self, text: str) -> str:
        """
        Optimize word order for Sinhala (SOV structure)
        This is a simplified version - full implementation would require parsing
        """
        # Placeholder for word order optimization
        # Sinhala follows Subject-Object-Verb order
        # Full implementation would need dependency parsing
        return text
    
    def _apply_context(self, text: str, context: Optional[List[str]]) -> str:
        """Apply context-aware improvements"""
        if not context:
            return text
        
        # Check for pronoun consistency
        # Check for tense consistency
        # These would require more sophisticated NLP
        
        return text


class TranslationOptimizer:
    """
    Main translation quality optimizer combining caching and grammar improvements
    """
    
    def __init__(self, cache_size: int = 10000):
        """
        Initialize translation optimizer
        
        Args:
            cache_size: Maximum cache size
        """
        self.cache = TranslationCache(max_size=cache_size)
        self.grammar = GrammarOptimizer()
        self.total_optimizations = 0
        
        logger.info(f"📝 Translation optimizer initialized (cache size: {cache_size})")
    
    def optimize_translation(
        self,
        source_text: str,
        translation: str,
        source_lang: str = "auto",
        target_lang: str = "sin_Sinh",
        context: Optional[List[str]] = None,
        use_cache: bool = True
    ) -> Tuple[str, Dict]:
        """
        Optimize translation quality
        
        Args:
            source_text: Original text
            translation: Translated text
            source_lang: Source language code
            target_lang: Target language code
            context: Previous sentences for context
            use_cache: Whether to use cache
            
        Returns:
            Tuple of (optimized_translation, metadata)
        """
        metadata = {
            "cache_hit": False,
            "grammar_optimized": False,
            "original_translation": translation
        }
        
        # Check cache first
        if use_cache:
            cached = self.cache.get(source_text, source_lang, target_lang)
            if cached:
                metadata["cache_hit"] = True
                logger.debug(f"✅ Cache hit: {source_text[:30]}...")
                return cached, metadata
        
        # Apply grammar optimization
        optimized = self.grammar.optimize(translation, context)
        
        if optimized != translation:
            metadata["grammar_optimized"] = True
            self.total_optimizations += 1
        
        # Store in cache
        if use_cache:
            self.cache.put(source_text, optimized, source_lang, target_lang)
        
        return optimized, metadata
    
    def batch_optimize(
        self,
        translations: List[Tuple[str, str]],
        source_lang: str = "auto",
        target_lang: str = "sin_Sinh"
    ) -> List[Tuple[str, Dict]]:
        """
        Optimize multiple translations in batch
        
        Args:
            translations: List of (source_text, translation) tuples
            source_lang: Source language code
            target_lang: Target language code
            
        Returns:
            List of (optimized_translation, metadata) tuples
        """
        results = []
        context = []
        
        for source_text, translation in translations:
            optimized, metadata = self.optimize_translation(
                source_text, translation, source_lang, target_lang, context
            )
            results.append((optimized, metadata))
            context.append(optimized)
            
            # Keep context window to last 5 sentences
            if len(context) > 5:
                context.pop(0)
        
        return results
    
    def get_stats(self) -> Dict:
        """Get optimizer statistics"""
        return {
            "cache": self.cache.get_stats(),
            "grammar": {
                "corrections_made": self.grammar.corrections_made,
                "total_optimizations": self.total_optimizations
            }
        }
    
    def clear_cache(self):
        """Clear translation cache"""
        self.cache.clear()
        logger.info("🧹 Translation cache cleared")


# Example usage
if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    
    # Create optimizer
    optimizer = TranslationOptimizer(cache_size=1000)
    
    # Test translations
    test_cases = [
        ("Hello world", "හෙලෝ වර්ල්ඩ්"),
        ("How are you?", "කොහොමද ඔයා"),
        ("Thank you very much", "ඔයාට ගොඩක් ස්තූතියි"),
    ]
    
    print("\n🧪 Testing translation optimizer...\n")
    
    for source, translation in test_cases:
        optimized, metadata = optimizer.optimize_translation(source, translation)
        print(f"Source: {source}")
        print(f"Original: {translation}")
        print(f"Optimized: {optimized}")
        print(f"Metadata: {metadata}")
        print()
    
    # Test cache hit
    print("\n🔁 Testing cache (should hit)...\n")
    optimized, metadata = optimizer.optimize_translation("Hello world", "හෙලෝ වර්ල්ඩ්")
    print(f"Cache hit: {metadata['cache_hit']}")
    
    # Show stats
    print("\n📊 Optimizer statistics:")
    stats = optimizer.get_stats()
    print(f"Cache: {stats['cache']}")
    print(f"Grammar: {stats['grammar']}")
