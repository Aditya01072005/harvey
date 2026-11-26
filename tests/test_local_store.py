
import pytest
import sqlite3

from sellbird.local_store import LocalStore


@pytest.fixture
def store(tmp_path):
    return LocalStore(
        db_path=str(tmp_path / "local_test.db")
    )


@pytest.mark.asyncio
async def test_business_operations(store):
    await store.init_db()

    business = await store.create_business(
        name="Demo AI Solutions",
        description="AI software provider",
        industry="Technology",
    )

    assert business["name"] == "Demo AI Solutions"

    businesses = await store.list_businesses()
    assert len(businesses) == 1

    updated = await store.update_business_profile(
        business["id"],
        {"industry": "Artificial Intelligence"},
    )

    assert updated["profile"]["industry"] == (
        "Artificial Intelligence"
    )


@pytest.mark.asyncio
async def test_multiple_products(store):
    await store.init_db()

    business = await store.create_business("Demo AI")

    product_a = await store.create_product(
        business["id"],
        "Inventory AI",
        "Automates inventory management",
        benefits=["Reduce stock shortages"],
    )

    product_b = await store.create_product(
        business["id"],
        "Support AI",
        "Automates customer support",
    )

    products = await store.list_products(
        business["id"]
    )

    assert len(products) == 2
    assert product_a["id"] != product_b["id"]
    assert product_a["benefits"] == [
        "Reduce stock shortages"
    ]


@pytest.mark.asyncio
async def test_icp_isolation(store):
    await store.init_db()

    business = await store.create_business("Demo AI")

    a = await store.create_product(
        business["id"], "Inventory AI", "Inventory"
    )

    b = await store.create_product(
        business["id"], "Support AI", "Support"
    )

    await store.save_icp(
        a["id"], {"industry": "Retail"}
    )

    await store.save_icp(
        b["id"], {"industry": "SaaS"}
    )

    icp_a = await store.get_icp(a["id"])
    icp_b = await store.get_icp(b["id"])

    assert icp_a["profile"]["industry"] == "Retail"
    assert icp_b["profile"]["industry"] == "SaaS"

    await store.save_icp(
        a["id"], {"industry": "Manufacturing"}
    )

    updated = await store.get_icp(a["id"])

    assert updated["id"] == icp_a["id"]
    assert updated["profile"]["industry"] == (
        "Manufacturing"
    )

    unchanged = await store.get_icp(b["id"])
    assert unchanged["profile"]["industry"] == "SaaS"


@pytest.mark.asyncio
async def test_prospect_isolation(store):
    await store.init_db()

    business = await store.create_business("Demo AI")

    a = await store.create_product(
        business["id"], "Product A", "Description A"
    )

    b = await store.create_product(
        business["id"], "Product B", "Description B"
    )

    prospect = await store.create_prospect(
        a["id"],
        company_name="Demo Retail",
        source_text="Expanding warehouse operations",
    )

    assert len(
        await store.list_prospects(a["id"])
    ) == 1

    assert await store.list_prospects(b["id"]) == []

    assert await store.get_prospect(
        b["id"], prospect["id"]
    ) is None

    result = await store.update_prospect(
        b["id"], prospect["id"], score=99
    )

    assert result is None

    assert not await store.delete_prospect(
        b["id"], prospect["id"]
    )

    original = await store.get_prospect(
        a["id"], prospect["id"]
    )

    assert original["score"] == 0


@pytest.mark.asyncio
async def test_prospect_intelligence(store):
    await store.init_db()

    business = await store.create_business("Demo AI")

    product = await store.create_product(
        business["id"], "Inventory AI", "Inventory"
    )

    prospect = await store.create_prospect(
        product["id"], "Demo Retail"
    )

    updated = await store.update_prospect(
        product["id"],
        prospect["id"],
        score=85,
        score_reason="Strong product fit",
        research_json={"industry": "Retail"},
        signals_json=["Warehouse expansion"],
        problem_statement="Inventory tracking delays",
        outreach_json={
            "subject": "Inventory automation",
            "body": "Sample outreach draft",
        },
        reply_classification_json={
            "intent": "interested"
        },
    )

    assert updated["score"] == 85
    assert updated["research"]["industry"] == "Retail"
    assert updated["signals"] == ["Warehouse expansion"]
    assert updated["outreach"]["subject"] == (
        "Inventory automation"
    )
    assert updated["reply_classification"]["intent"] == (
        "interested"
    )


@pytest.mark.asyncio
async def test_invalid_score(store):
    await store.init_db()

    business = await store.create_business("Demo AI")

    product = await store.create_product(
        business["id"], "Product", "Description"
    )

    prospect = await store.create_prospect(
        product["id"], "Demo Company"
    )

    for score in [-1, 101, 50.5, True]:
        with pytest.raises(ValueError):
            await store.update_prospect(
                product["id"],
                prospect["id"],
                score=score,
            )


@pytest.mark.asyncio
async def test_foreign_key_enforcement(store):
    await store.init_db()

    with pytest.raises(sqlite3.IntegrityError):
        await store.create_product(
            "nonexistent-business",
            "Invalid Product",
            "Description",
        )

    with pytest.raises(sqlite3.IntegrityError):
        await store.create_prospect(
            "nonexistent-product",
            "Invalid Prospect",
        )


@pytest.mark.asyncio
async def test_cascade_deletion(store):
    await store.init_db()

    business = await store.create_business("Demo AI")

    product = await store.create_product(
        business["id"], "Product", "Description"
    )

    await store.save_icp(
        product["id"], {"industry": "Retail"}
    )

    prospect = await store.create_prospect(
        product["id"], "Demo Company"
    )

    assert await store.delete_business(
        business["id"]
    )

    assert await store.get_business(
        business["id"]
    ) is None

    assert await store.get_product(
        product["id"]
    ) is None

    assert await store.get_icp(
        product["id"]
    ) is None

    assert await store.get_prospect(
        product["id"], prospect["id"]
    ) is None
