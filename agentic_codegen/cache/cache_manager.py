"""Cache management for performance optimization."""

import hashlib
from collections import OrderedDict
from typing import Any, Dict, Optional

from agentic_codegen.types.agent_types import CodeAnalysis


class LRUCache:
    """Least Recently Used (LRU) cache implementation."""

    def __init__(self, maxsize: int = 128):
        """Initialize LRU cache.

        Args:
            maxsize: Maximum cache size
        """
        self.maxsize = maxsize
        self.cache: OrderedDict[str, Any] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[Any]:
        """Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None
        """
        if key in self.cache:
            # Move to end (most recently used)
            self.cache.move_to_end(key)
            self.hits += 1
            return self.cache[key]
        self.misses += 1
        return None

    def put(self, key: str, value: Any) -> None:
        """Put value in cache.

        Args:
            key: Cache key
            value: Value to cache
        """
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value

        # Evict oldest item if cache is full
        if len(self.cache) > self.maxsize:
            self.cache.popitem(last=False)

    def clear(self) -> None:
        """Clear entire cache."""
        self.cache.clear()
        self.hits = 0
        self.misses = 0

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics.

        Returns:
            Cache stats dict
        """
        total = self.hits + self.misses
        hit_rate = self.hits / total if total > 0 else 0.0
        return {
            "size": len(self.cache),
            "maxsize": self.maxsize,
            "hits": self.hits,
            "misses": self.misses,
            "total_accesses": total,
            "hit_rate": hit_rate,
        }


class CodeAnalysisCache:
    """Specialized cache for code analysis results."""

    def __init__(self, maxsize: int = 256):
        """Initialize analysis cache.

        Args:
            maxsize: Maximum cache entries
        """
        self.cache = LRUCache(maxsize=maxsize)

    def _hash_code(self, code: str) -> str:
        """Generate hash of code for caching.

        Args:
            code: Code to hash

        Returns:
            SHA256 hash
        """
        return hashlib.sha256(code.encode()).hexdigest()

    def get(self, code: str) -> Optional[CodeAnalysis]:
        """Get cached analysis for code.

        Args:
            code: Code to look up

        Returns:
            Cached analysis or None
        """
        code_hash = self._hash_code(code)
        return self.cache.get(code_hash)

    def put(self, code: str, analysis: CodeAnalysis) -> None:
        """Cache code analysis.

        Args:
            code: Code analyzed
            analysis: Analysis result
        """
        code_hash = self._hash_code(code)
        self.cache.put(code_hash, analysis)

    def clear(self) -> None:
        """Clear cache."""
        self.cache.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics.

        Returns:
            Cache stats dict
        """
        return self.cache.get_stats()


class OperationCache:
    """General-purpose operation cache."""

    def __init__(self, maxsize: int = 512):
        """Initialize operation cache.

        Args:
            maxsize: Maximum cache entries
        """
        self.cache = LRUCache(maxsize=maxsize)

    def _hash_params(self, **kwargs: Any) -> str:
        """Generate hash of parameters.

        Args:
            **kwargs: Parameters to hash

        Returns:
            SHA256 hash
        """
        params_str = "|".join(
            f"{k}={str(v)}" for k, v in sorted(kwargs.items())
        )
        return hashlib.sha256(params_str.encode()).hexdigest()

    def get(self, operation: str, **kwargs: Any) -> Optional[Any]:
        """Get cached operation result.

        Args:
            operation: Operation name
            **kwargs: Operation parameters

        Returns:
            Cached result or None
        """
        params_hash = self._hash_params(**kwargs)
        key = f"{operation}:{params_hash}"
        return self.cache.get(key)

    def put(self, operation: str, result: Any, **kwargs: Any) -> None:
        """Cache operation result.

        Args:
            operation: Operation name
            result: Operation result
            **kwargs: Operation parameters
        """
        params_hash = self._hash_params(**kwargs)
        key = f"{operation}:{params_hash}"
        self.cache.put(key, result)

    def clear(self) -> None:
        """Clear cache."""
        self.cache.clear()

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return self.cache.get_stats()


# Global cache instances
_code_analysis_cache = CodeAnalysisCache()
_operation_cache = OperationCache()


def get_code_analysis_cache() -> CodeAnalysisCache:
    """Get global code analysis cache."""
    return _code_analysis_cache


def get_operation_cache() -> OperationCache:
    """Get global operation cache."""
    return _operation_cache


def clear_all_caches() -> None:
    """Clear all caches."""
    _code_analysis_cache.clear()
    _operation_cache.clear()
