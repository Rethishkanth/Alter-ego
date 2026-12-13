"""Embedders: fastembed (ONNX, local) and a deterministic hash embedder for tests. Never logs texts."""
from __future__ import annotations

import hashlib
import logging
import re
import threading
from pathlib import Path
from typing import Protocol

import numpy as np

from app.core.errors import EmbedderUnavailable

logger = logging.getLogger("app.embeddings")

DIM = 384


class Embedder(Protocol):
    model_id: str
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...


def _normalise(arr: np.ndarray) -> np.ndarray:
    arr = np.asarray(arr, dtype=np.float32)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (arr / norms).astype(np.float32)


class FastEmbedder:
    dim = DIM

    def __init__(self, model_name: str, models_dir: Path, threads: int = 4,
                 allow_download: bool = False, batch_size: int = 256):
        self.model_name = model_name
        self.model_id = f"fastembed:{model_name}"
        self.cache_dir = Path(models_dir) / "fastembed"
        self.threads = threads
        self.allow_download = allow_download
        self.batch_size = batch_size
        self._model = None
        self._lock = threading.Lock()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        with self._lock:
            if self._model is not None:
                return
            try:
                from fastembed import TextEmbedding

                self.cache_dir.mkdir(parents=True, exist_ok=True)
                self._model = TextEmbedding(
                    model_name=self.model_name, cache_dir=str(self.cache_dir), threads=self.threads,
                    local_files_only=not self.allow_download)
            except Exception as err:
                logger.warning("embedder load failed: %s", type(err).__name__)
                kind = type(err).__name__
                raise EmbedderUnavailable(detail=f"fastembed load failed: {kind}") from err

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, DIM), dtype=np.float32)
        self.load()
        with self._lock:
            vectors = list(self._model.embed(texts, batch_size=self.batch_size))
        return _normalise(np.vstack(vectors))


_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class HashEmbedder:
    """Deterministic feature hashing of lowercase word tokens and character trigrams."""

    model_id = "hash:v1"
    dim = DIM

    @staticmethod
    def _features(text: str) -> list[str]:
        words = _TOKEN_RE.findall(text.lower())
        feats = [f"w:{w}" for w in words]
        for w in words:
            padded = f"^{w}$"
            feats.extend(f"t:{padded[i:i + 3]}" for i in range(max(len(padded) - 2, 1)))
        return feats

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), DIM), dtype=np.float32)
        for row, text in enumerate(texts):
            for feat in self._features(text):
                h = int.from_bytes(hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest(), "big")
                out[row, h % DIM] += 1.0 if (h >> 32) & 1 else -1.0
        return _normalise(out)
