"""Text embedders: a local Sentence Transformers model and an offline hashing stand-in."""

import hashlib
from collections.abc import Sequence
from typing import Protocol

import numpy as np

from answer_reuse.text import tokenize

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
"""Default embedding model (Apache-2.0)."""

DEFAULT_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
"""Hugging Face commit of ``DEFAULT_MODEL`` used for the published measurements."""


class Embedder(Protocol):
    """Turns texts into fixed-size vectors."""

    name: str

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Embed texts.

        Args:
            texts: Texts to embed.

        Returns:
            Float32 array of shape ``(len(texts), dim)``.
        """
        ...


class SentenceTransformerEmbedder:
    """Run a Sentence Transformers model locally.

    The model is downloaded once from Hugging Face and cached by the library.
    Requires the ``embeddings`` extra.

    Attributes:
        name: ``<model>@<revision>``, recorded in result files.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        *,
        revision: str | None = DEFAULT_REVISION,
        device: str | None = None,
        batch_size: int = 64,
    ):
        """Load the model.

        Args:
            model_name: Hugging Face model id.
            revision: Commit hash to pin; ``None`` uses the latest.
            device: Torch device such as ``cpu`` or ``mps``; ``None`` lets the library choose.
            batch_size: Texts per forward pass.
        """
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name, revision=revision, device=device)
        self._batch_size = batch_size
        self.name = f"{model_name}@{revision or 'latest'}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Embed texts with L2 normalisation.

        Args:
            texts: Texts to embed.

        Returns:
            Float32 array of shape ``(len(texts), dim)``.
        """
        vectors = self._model.encode(
            list(texts),
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=len(texts) > 1000,
        )
        return np.asarray(vectors, dtype=np.float32)


class HashingEmbedder:
    """Deterministic bag-of-words hashing vectors for tests and offline runs.

    This is not a semantic model: it only measures word overlap. Use it to check
    the plumbing without downloading weights, never for reported results.

    Attributes:
        name: Label recorded in result files.
        dim: Vector size.
    """

    def __init__(self, dim: int = 512):
        """Set the vector size.

        Args:
            dim: Number of hash buckets.
        """
        self.dim = dim
        self.name = f"hashing-{dim}"

    def embed(self, texts: Sequence[str]) -> np.ndarray:
        """Hash each token and its neighbour pair into signed buckets.

        Args:
            texts: Texts to embed.

        Returns:
            Float32 array of shape ``(len(texts), dim)``.
        """
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            tokens = tokenize(text)
            features = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
            for feature in features:
                digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
                value = int.from_bytes(digest, "little")
                sign = 1.0 if value & 1 else -1.0
                out[row, (value >> 1) % self.dim] += sign
        return out
