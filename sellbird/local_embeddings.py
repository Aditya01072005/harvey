
import logging
import threading
import time

from pathlib import Path

import numpy as np


logger = logging.getLogger("sellbird.embeddings")

MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "models"
    / MODEL_NAME
)


class EmbeddingError(RuntimeError):
    pass


class LocalEmbeddingEngine:

    def __init__(
        self,
        model_path: str | Path | None = None,
    ):
        self.model_path = Path(
            model_path or DEFAULT_MODEL_PATH
        ).resolve()

        self._model = None
        self._lock = threading.RLock()

    def load(self):

        with self._lock:

            if self._model is not None:
                return self._model

            if not self.model_path.is_dir():
                raise EmbeddingError(
                    f"Local embedding model not found: "
                    f"{self.model_path}. "
                    "Download the model during initial setup."
                )

            try:
                from sentence_transformers import (
                    SentenceTransformer,
                )

                model = SentenceTransformer(
                    str(self.model_path),
                    device="cpu",
                    local_files_only=True,
                    trust_remote_code=False,
                )

                dimension = (
                    model.get_embedding_dimension()
                )

                if dimension != EMBEDDING_DIMENSION:
                    raise EmbeddingError(
                        f"Unexpected embedding dimension: "
                        f"{dimension}"
                    )

                self._model = model

                logger.info(
                    "Local embedding model loaded: %s "
                    "device=cpu dimension=%d",
                    MODEL_NAME,
                    dimension,
                )

                return self._model

            except Exception as exc:
                raise EmbeddingError(
                    f"Local model loading failed: {exc}"
                ) from exc

    def embed(self, texts: list[str]) -> np.ndarray:

        if not texts:
            raise ValueError("No texts supplied")

        if any(
            not isinstance(text, str)
            or not text.strip()
            for text in texts
        ):
            raise ValueError(
                "Embedding texts must be non-empty strings"
            )

        started = time.monotonic()

        try:
            with self._lock:
                model = self.load()

                vectors = model.encode(
                    texts,
                    batch_size=8,
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )

            vectors = np.asarray(
                vectors,
                dtype=np.float32,
            )

            if vectors.shape != (
                len(texts),
                EMBEDDING_DIMENSION,
            ):
                raise EmbeddingError(
                    "Unexpected embedding output shape"
                )

            if not np.isfinite(vectors).all():
                raise EmbeddingError(
                    "Invalid embedding values"
                )

            logger.info(
                "Local embedding inference model=%s "
                "texts=%d duration_ms=%d",
                MODEL_NAME,
                len(texts),
                int(
                    (time.monotonic() - started) * 1000
                ),
            )

            return vectors

        except EmbeddingError:
            raise

        except Exception as exc:
            raise EmbeddingError(
                f"Embedding inference failed: {exc}"
            ) from exc

    @staticmethod
    def chunk_text(
        text: str,
        chunk_size: int = 120,
        overlap: int = 20,
    ) -> list[str]:

        if chunk_size <= 0:
            raise ValueError(
                "Chunk size must be positive"
            )

        if not 0 <= overlap < chunk_size:
            raise ValueError(
                "Overlap must be smaller than chunk size"
            )

        words = text.split()

        if not words:
            return []

        chunks = []
        step = chunk_size - overlap

        for start in range(0, len(words), step):

            end = start + chunk_size

            chunks.append(
                " ".join(words[start:end])
            )

            if end >= len(words):
                break

        return chunks

    @staticmethod
    def similarity(
        first: np.ndarray,
        second: np.ndarray,
    ) -> float:

        first = np.asarray(first, dtype=np.float32)
        second = np.asarray(second, dtype=np.float32)

        if first.shape != (EMBEDDING_DIMENSION,):
            raise ValueError("Invalid first vector")

        if second.shape != (EMBEDDING_DIMENSION,):
            raise ValueError("Invalid second vector")

        if not (
            np.isfinite(first).all()
            and np.isfinite(second).all()
        ):
            raise ValueError("Non-finite vector values")

        denominator = (
            np.linalg.norm(first)
            * np.linalg.norm(second)
        )

        if denominator == 0:
            raise ValueError("Zero-length vector")

        score = float(
            np.dot(first, second) / denominator
        )

        return float(np.clip(score, -1.0, 1.0))

    def search(
        self,
        query: str,
        documents: list[str],
        top_k: int = 3,
    ) -> list[dict]:

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be positive")

        if not documents:
            return []

        vectors = self.embed(
            [query] + documents
        )

        query_vector = vectors[0]
        document_vectors = vectors[1:]

        scores = document_vectors @ query_vector

        indices = np.argsort(scores)[::-1][:top_k]

        return [
            {
                "index": int(index),
                "text": documents[index],
                "similarity": float(scores[index]),
            }
            for index in indices
        ]
