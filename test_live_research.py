
import asyncio
import json
import logging
import sys
import tempfile

from pathlib import Path

from sellbird.local_store import LocalStore
from sellbird.local_evidence import LocalEvidenceStore
from sellbird.local_research import LocalResearchCollector


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
    stream=sys.stdout,
)


async def main():

    with tempfile.TemporaryDirectory() as directory:

        store = LocalStore(
            db_path=str(
                Path(directory) / "research_test.db"
            )
        )

        await store.init_db()

        business = await store.create_business(
            name="Demo Software Solutions"
        )

        product = await store.create_product(
            business_id=business["id"],
            name="Documentation AI",
            description=(
                "AI-powered documentation "
                "search and knowledge management"
            ),
        )

        prospect = await store.create_prospect(
            product_id=product["id"],
            company_name="Python Software Foundation",
            website="https://www.python.org/",
        )

        evidence = LocalEvidenceStore(store)

        collector = LocalResearchCollector(
            store=store,
            evidence=evidence,
        )

        print("\n=== LIVE WEBSITE COLLECTION ===")

        result = await collector.collect_prospect(
            product_id=product["id"],
            prospect_id=prospect["id"],
            url="https://www.python.org/",
        )

        print("Source:", result["source_url"])
        print("Characters:", result["characters"])
        print("Indexing:", result["indexing"])

        assert result["characters"] > 50
        assert result["indexing"]["inserted"] > 0

        print("\n=== PERSISTENT EVIDENCE ===")

        count = await evidence.count(
            product["id"],
            prospect["id"],
        )

        print("Stored chunks:", count)

        assert count > 0

        print("\n=== SEMANTIC RETRIEVAL ===")

        results = await evidence.search(
            product_id=product["id"],
            prospect_id=prospect["id"],
            query="Python documentation and tutorials",
            top_k=3,
        )

        print(json.dumps(
            results,
            indent=2,
            ensure_ascii=False,
        ))

        assert len(results) > 0

        print("\n=== CACHED PROSPECT DATA ===")

        cached = await store.get_prospect(
            product["id"],
            prospect["id"],
        )

        assert cached["source_text"]
        assert cached["source_url"]

        print(
            "Cached characters:",
            len(cached["source_text"]),
        )

        print("\nLIVE RESEARCH INTEGRATION: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
