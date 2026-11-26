
import numpy as np
import pytest

from sellbird.local_store import LocalStore
from sellbird.local_evidence import LocalEvidenceStore
from sellbird.local_embeddings import LocalEmbeddingEngine


class TestEmbeddingEngine(LocalEmbeddingEngine):

    __test__ = False

    def embed(self, texts):

        vectors = []

        for text in texts:

            vector = np.zeros(384, dtype=np.float32)
            text = text.lower()

            if "inventory" in text or "warehouse" in text:
                vector[0] = 1.0

            elif "marketing" in text:
                vector[1] = 1.0

            else:
                vector[2] = 1.0

            vectors.append(vector)

        return np.asarray(vectors)


async def setup_store(tmp_path):

    store = LocalStore(
        db_path=str(tmp_path / "evidence_test.db")
    )

    await store.init_db()

    business = await store.create_business(
        name="Demo Business"
    )

    product = await store.create_product(
        business_id=business["id"],
        name="Inventory AI",
        description="Inventory management software",
    )

    prospect = await store.create_prospect(
        product_id=product["id"],
        company_name="Demo Retail",
    )

    evidence = LocalEvidenceStore(
        store=store,
        engine=TestEmbeddingEngine(),
    )

    return store, evidence, business, product, prospect


@pytest.mark.asyncio
async def test_index_evidence(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    result = await evidence.index_text(
        product["id"],
        prospect["id"],
        "Warehouse inventory tracking",
        "https://example.com",
    )

    assert result["inserted"] == 1

    assert await evidence.count(
        product["id"],
        prospect["id"],
    ) == 1


@pytest.mark.asyncio
async def test_duplicate_prevention(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    text = "Warehouse inventory tracking"

    await evidence.index_text(
        product["id"],
        prospect["id"],
        text,
    )

    result = await evidence.index_text(
        product["id"],
        prospect["id"],
        text,
    )

    assert result["inserted"] == 0
    assert result["duplicates"] == 1


@pytest.mark.asyncio
async def test_semantic_retrieval(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    await evidence.index_text(
        product["id"],
        prospect["id"],
        "Warehouse inventory management",
        "https://example.com/inventory",
    )

    await evidence.index_text(
        product["id"],
        prospect["id"],
        "Social media marketing services",
        "https://example.com/marketing",
    )

    results = await evidence.search(
        product["id"],
        prospect["id"],
        "Inventory software",
        top_k=1,
    )

    assert len(results) == 1
    assert "Warehouse" in results[0]["content"]
    assert results[0]["similarity"] == pytest.approx(1.0)

    assert results[0]["source_url"] == (
        "https://example.com/inventory"
    )


@pytest.mark.asyncio
async def test_persistent_storage(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    await evidence.index_text(
        product["id"],
        prospect["id"],
        "Inventory forecasting",
    )

    reopened_store = LocalStore(
        db_path=str(tmp_path / "evidence_test.db")
    )

    await reopened_store.init_db()

    reopened_evidence = LocalEvidenceStore(
        store=reopened_store,
        engine=TestEmbeddingEngine(),
    )

    assert await reopened_evidence.count(
        product["id"],
        prospect["id"],
    ) == 1

    results = await reopened_evidence.search(
        product["id"],
        prospect["id"],
        "Inventory",
    )

    assert results[0]["content"] == "Inventory forecasting"


@pytest.mark.asyncio
async def test_cross_product_isolation(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    other_product = await store.create_product(
        business_id=business["id"],
        name="Marketing AI",
        description="Marketing software",
    )

    with pytest.raises(ValueError):
        await evidence.index_text(
            other_product["id"],
            prospect["id"],
            "Private prospect evidence",
        )

    with pytest.raises(ValueError):
        await evidence.search(
            other_product["id"],
            prospect["id"],
            "Inventory",
        )

    with pytest.raises(ValueError):
        await evidence.count(
            other_product["id"],
            prospect["id"],
        )


@pytest.mark.asyncio
async def test_empty_evidence(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    with pytest.raises(ValueError):
        await evidence.index_text(
            product["id"],
            prospect["id"],
            "   ",
        )


@pytest.mark.asyncio
async def test_empty_search(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    results = await evidence.search(
        product["id"],
        prospect["id"],
        "Inventory",
    )

    assert results == []


@pytest.mark.asyncio
async def test_cascade_deletion(tmp_path):

    store, evidence, business, product, prospect = (
        await setup_store(tmp_path)
    )

    await evidence.index_text(
        product["id"],
        prospect["id"],
        "Inventory management",
    )

    await store.delete_prospect(
        product["id"],
        prospect["id"],
    )

    row = await store._fetch_one(
        """
        SELECT COUNT(*) AS total
        FROM local_evidence_chunks
        WHERE prospect_id = ?
        """,
        (prospect["id"],),
    )

    assert row["total"] == 0
