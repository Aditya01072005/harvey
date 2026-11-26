
import asyncio
import hashlib
import uuid

import numpy as np

from sellbird.local_store import LocalStore
from sellbird.local_embeddings import (
    LocalEmbeddingEngine,
    MODEL_NAME,
    EMBEDDING_DIMENSION,
)


class LocalEvidenceStore:

    def __init__(
        self,
        store: LocalStore,
        engine: LocalEmbeddingEngine | None = None,
    ):
        self.store = store
        self.engine = engine or LocalEmbeddingEngine()

    async def _validate_prospect(
        self,
        product_id: str,
        prospect_id: str,
    ):
        prospect = await self.store.get_prospect(
            product_id,
            prospect_id,
        )

        if prospect is None:
            raise ValueError(
                "Prospect not found for this product"
            )

        return prospect

    async def index_text(
        self,
        product_id: str,
        prospect_id: str,
        text: str,
        source_url: str = "",
    ) -> dict:

        await self._validate_prospect(
            product_id,
            prospect_id,
        )

        chunks = self.engine.chunk_text(text)

        if not chunks:
            raise ValueError("No evidence text supplied")

        existing = await self.store._fetch_all(
            """
            SELECT content_hash
            FROM local_evidence_chunks
            WHERE product_id = ?
              AND prospect_id = ?
              AND embedding_model = ?
            """,
            (product_id, prospect_id, MODEL_NAME),
        )

        known_hashes = {
            row["content_hash"]
            for row in existing
        }

        pending = []

        for chunk in chunks:

            digest = hashlib.sha256(
                chunk.encode("utf-8")
            ).hexdigest()

            if digest not in known_hashes:
                pending.append((chunk, digest))
                known_hashes.add(digest)

        if not pending:
            return {
                "total_chunks": len(chunks),
                "inserted": 0,
                "duplicates": len(chunks),
            }

        vectors = await asyncio.to_thread(
            self.engine.embed,
            [chunk for chunk, _ in pending],
        )

        inserted = 0

        async with self.store._connect() as db:

            for (chunk, digest), vector in zip(
                pending,
                vectors,
            ):

                cursor = await db.execute(
                    """
                    INSERT INTO local_evidence_chunks (
                        id,
                        product_id,
                        prospect_id,
                        source_url,
                        content,
                        content_hash,
                        embedding,
                        embedding_model,
                        embedding_dimension
                    )
                    SELECT ?, ?, ?, ?, ?, ?, ?, ?, ?
                    WHERE EXISTS (
                        SELECT 1
                        FROM local_product_prospects
                        WHERE id = ?
                          AND product_id = ?
                    )
                    ON CONFLICT (
                        product_id,
                        prospect_id,
                        content_hash,
                        embedding_model
                    ) DO NOTHING
                    """,
                    (
                        str(uuid.uuid4()),
                        product_id,
                        prospect_id,
                        source_url,
                        chunk,
                        digest,
                        vector.astype("<f4").tobytes(),
                        MODEL_NAME,
                        EMBEDDING_DIMENSION,
                        prospect_id,
                        product_id,
                    ),
                )

                inserted += cursor.rowcount

            await db.commit()

        return {
            "total_chunks": len(chunks),
            "inserted": inserted,
            "duplicates": len(chunks) - inserted,
        }

    async def search(
        self,
        product_id: str,
        prospect_id: str,
        query: str,
        top_k: int = 3,
    ) -> list[dict]:

        await self._validate_prospect(
            product_id,
            prospect_id,
        )

        if not query.strip():
            raise ValueError("Query cannot be empty")

        if top_k <= 0:
            raise ValueError("top_k must be positive")

        rows = await self.store._fetch_all(
            """
            SELECT id, content, source_url, embedding
            FROM local_evidence_chunks
            WHERE product_id = ?
              AND prospect_id = ?
              AND embedding_model = ?
              AND embedding_dimension = ?
            """,
            (
                product_id,
                prospect_id,
                MODEL_NAME,
                EMBEDDING_DIMENSION,
            ),
        )

        if not rows:
            return []

        query_vectors = await asyncio.to_thread(
            self.engine.embed,
            [query],
        )

        query_vector = query_vectors[0]

        results = []

        for row in rows:

            vector = np.frombuffer(
                row["embedding"],
                dtype="<f4",
            )

            similarity = self.engine.similarity(
                query_vector,
                vector,
            )

            results.append({
                "id": row["id"],
                "content": row["content"],
                "source_url": row["source_url"],
                "similarity": similarity,
            })

        results.sort(
            key=lambda item: item["similarity"],
            reverse=True,
        )

        return results[:top_k]

    async def count(
        self,
        product_id: str,
        prospect_id: str,
    ) -> int:

        await self._validate_prospect(
            product_id,
            prospect_id,
        )

        row = await self.store._fetch_one(
            """
            SELECT COUNT(*) AS total
            FROM local_evidence_chunks
            WHERE product_id = ?
              AND prospect_id = ?
            """,
            (product_id, prospect_id),
        )

        return row["total"]
