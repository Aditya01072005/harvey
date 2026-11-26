
import asyncio
import json
import logging
import sys
import tempfile

from pathlib import Path

from sellbird.local_store import LocalStore
from sellbird.local_evidence import LocalEvidenceStore
from sellbird.local_intelligence import LocalIntelligence


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
    stream=sys.stdout,
)


async def main():

    with tempfile.TemporaryDirectory() as directory:

        store = LocalStore(
            db_path=str(Path(directory) / "offline.db")
        )

        await store.init_db()

        business = await store.create_business(
            name="Demo AI Solutions",
            description="Business automation software",
        )

        product = await store.create_product(
            business_id=business["id"],
            name="Inventory AI",
            description=(
                "Inventory forecasting and "
                "warehouse management software"
            ),
        )

        source_text = (
            "Demo Retail Group operates 25 retail stores "
            "and three warehouses. The company plans to "
            "open two additional warehouses. It is hiring "
            "inventory managers and currently uses "
            "spreadsheets for stock tracking."
        )

        prospect = await store.create_prospect(
            product_id=product["id"],
            company_name="Demo Retail Group",
            source_text=source_text,
            source_url="",
        )

        print("\n=== OFFLINE EVIDENCE INDEXING ===")

        evidence = LocalEvidenceStore(store)

        indexed = await evidence.index_text(
            product["id"],
            prospect["id"],
            source_text,
        )

        print(indexed)

        assert indexed["inserted"] > 0

        engine = LocalIntelligence(
            store=store,
            model="qwen3:4b",
        )

        # Reuse the loaded embedding model to save RAM.
        engine.evidence = evidence

        print("\n=== OFFLINE CONTEXT RETRIEVAL ===")

        context = await engine._context(
            product["id"],
            prospect["id"],
        )

        assert context["retrieval_status"] == "completed"
        assert context["retrieved_evidence"]

        print(json.dumps(
            context["retrieved_evidence"],
            indent=2,
        ))

        print("\n=== OFFLINE AI PROSPECT RESEARCH ===")

        research = await engine.research_prospect(
            product["id"],
            prospect["id"],
        )

        print(json.dumps(research, indent=2))

        assert research["company_summary"]
        assert research["observed_facts"]

        print("\n=== OFFLINE BUYING SIGNALS ===")

        signals = await engine.classify_buying_signals(
            product["id"],
            prospect["id"],
        )

        print(json.dumps(signals, indent=2))

        assert signals["signals"]

        print("\n=== DATABASE VERIFICATION ===")

        saved = await store.get_prospect(
            product["id"],
            prospect["id"],
        )

        assert saved["research"]
        assert saved["signals"]

        print("\nOFFLINE RAG INTEGRATION: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
