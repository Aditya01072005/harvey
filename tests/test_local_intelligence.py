
import pytest
from unittest.mock import AsyncMock

from sellbird.local_store import LocalStore
from sellbird.local_intelligence import (
    LocalIntelligence,
    IntelligenceError,
)


async def setup_engine(tmp_path):
    store = LocalStore(
        db_path=str(tmp_path / "intelligence.db")
    )

    await store.init_db()

    business = await store.create_business(
        name="Demo AI Solutions",
        description="AI inventory management software",
        industry="Technology",
    )

    product = await store.create_product(
        business["id"],
        "Inventory AI",
        "Automates inventory tracking",
        benefits=["Reduce stock shortages"],
    )

    prospect = await store.create_prospect(
        product["id"],
        company_name="Demo Retail",
        source_text=(
            "Demo Retail is expanding warehouse "
            "operations and hiring inventory managers."
        ),
    )

    engine = LocalIntelligence(store)

    engine.brain.preflight = AsyncMock(
        return_value=None
    )

    engine.brain.think_json = AsyncMock()

    return store, engine, business, product, prospect


@pytest.mark.asyncio
async def test_business_profile(tmp_path):
    store, engine, business, _, _ = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "summary": "AI inventory software provider",
        "industry": "Technology",
        "value_proposition": "Automated inventory tracking",
        "target_markets": ["Retail"],
        "strengths": ["Automation"],
        "assumptions": [],
    }

    result = await engine.generate_business_profile(
        business["id"]
    )

    saved = await store.get_business(business["id"])

    assert result == saved["profile"]
    engine.brain.think_json.assert_awaited_once()


@pytest.mark.asyncio
async def test_product_icp(tmp_path):
    store, engine, _, product, _ = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "industries": ["Retail"],
        "company_size": "50-500 employees",
        "decision_makers": ["Operations Manager"],
        "pain_points": ["Inventory shortages"],
        "buying_signals": ["Warehouse expansion"],
        "qualification_criteria": ["Multiple warehouses"],
        "disqualification_criteria": ["No inventory"],
    }

    result = await engine.generate_icp(product["id"])

    saved = await store.get_icp(product["id"])

    assert result == saved["profile"]


@pytest.mark.asyncio
async def test_prospect_research(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "company_summary": "Expanding retailer",
        "industry": "Retail",
        "business_activities": ["Warehouse operations"],
        "observed_facts": ["Hiring inventory managers"],
        "potential_needs": ["Inventory automation"],
        "evidence": ["Expanding warehouse operations"],
        "unknowns": ["Budget"],
    }

    result = await engine.research_prospect(
        product["id"], prospect["id"]
    )

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert result == saved["research"]


@pytest.mark.asyncio
async def test_buying_signals(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "signals": ["Warehouse expansion"],
        "evidence": ["Expanding warehouse operations"],
        "signal_strength": "medium",
        "reasoning": "Potential inventory management need",
    }

    result = await engine.classify_buying_signals(
        product["id"], prospect["id"]
    )

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert saved["signals"] == result["signals"]


@pytest.mark.asyncio
async def test_problem_statement(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "problem_statement": (
            "Possible inventory tracking difficulties"
        ),
        "potential_business_impact": "Stock shortages",
        "product_relevance": "Automated tracking",
        "supporting_evidence": ["Warehouse expansion"],
        "assumptions": ["Existing tracking may be manual"],
    }

    result = await engine.generate_problem_statement(
        product["id"], prospect["id"]
    )

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert saved["problem_statement"] == (
        result["problem_statement"]
    )


@pytest.mark.asyncio
async def test_personalized_outreach(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "subject": "Warehouse expansion",
        "body": (
            "As your warehouse operations expand, "
            "would inventory automation be useful?"
        ),
        "personalization_reason": "Warehouse expansion",
    }

    result = await engine.generate_outreach(
        product["id"], prospect["id"]
    )

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert saved["outreach"] == result


@pytest.mark.asyncio
async def test_prospect_scoring(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "icp_fit": 35,
        "need": 25,
        "buying_signals": 15,
        "evidence_quality": 8,
        "reasoning": "Relevant warehouse expansion",
    }

    result = await engine.score_prospect(
        product["id"], prospect["id"]
    )

    assert result["score"] == 83

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert saved["score"] == 83


@pytest.mark.asyncio
async def test_reply_classification(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "intent": "interested",
        "sentiment": "positive",
        "reasoning": "Requested a product demonstration",
        "recommended_action": "Offer a demonstration",
    }

    result = await engine.classify_reply(
        product["id"],
        prospect["id"],
        "Interested. Can you arrange a demo?",
    )

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert saved["reply_classification"] == result
    assert saved["reply_text"].startswith("Interested")


@pytest.mark.asyncio
async def test_ollama_unavailable(tmp_path):
    _, engine, business, _, _ = (
        await setup_engine(tmp_path)
    )

    engine.brain.preflight.return_value = (
        "Connection refused"
    )

    with pytest.raises(IntelligenceError):
        await engine.generate_business_profile(
            business["id"]
        )

    engine.brain.think_json.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_json(tmp_path):
    _, engine, business, _, _ = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = None

    with pytest.raises(IntelligenceError):
        await engine.generate_business_profile(
            business["id"]
        )


@pytest.mark.asyncio
async def test_missing_fields(tmp_path):
    _, engine, business, _, _ = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "summary": "Incomplete response"
    }

    with pytest.raises(IntelligenceError):
        await engine.generate_business_profile(
            business["id"]
        )


@pytest.mark.asyncio
async def test_invalid_scoring(tmp_path):
    store, engine, _, product, prospect = (
        await setup_engine(tmp_path)
    )

    engine.brain.think_json.return_value = {
        "icp_fit": 100,
        "need": 25,
        "buying_signals": 15,
        "evidence_quality": 8,
        "reasoning": "Invalid score",
    }

    with pytest.raises(IntelligenceError):
        await engine.score_prospect(
            product["id"], prospect["id"]
        )

    saved = await store.get_prospect(
        product["id"], prospect["id"]
    )

    assert saved["score"] == 0


@pytest.mark.asyncio
async def test_cross_product_isolation(tmp_path):
    store, engine, business, _, prospect = (
        await setup_engine(tmp_path)
    )

    another_product = await store.create_product(
        business["id"],
        "Support AI",
        "Customer support automation",
    )

    with pytest.raises(ValueError):
        await engine.research_prospect(
            another_product["id"],
            prospect["id"],
        )

    engine.brain.think_json.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_cached_evidence(tmp_path):
    store, engine, _, product, _ = (
        await setup_engine(tmp_path)
    )

    prospect = await store.create_prospect(
        product["id"],
        "Company Without Evidence",
    )

    with pytest.raises(ValueError):
        await engine.research_prospect(
            product["id"], prospect["id"]
        )

    engine.brain.think_json.assert_not_awaited()
