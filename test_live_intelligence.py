
import asyncio
import json
import logging
import sys
import tempfile
import time
from pathlib import Path

from sellbird.local_store import LocalStore
from sellbird.local_intelligence import LocalIntelligence


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
    stream=sys.stdout,
)


async def main():
    with tempfile.TemporaryDirectory() as directory:

        store = LocalStore(
            db_path=str(Path(directory) / "live_test.db")
        )

        await store.init_db()

        engine = LocalIntelligence(
            store,
            model="qwen3:4b",
        )

        business = await store.create_business(
            name="Demo AI Solutions",
            description=(
                "A software company developing AI-powered "
                "inventory and warehouse management solutions."
            ),
            industry="Enterprise Software",
        )

        product = await store.create_product(
            business_id=business["id"],
            name="Inventory AI",
            description=(
                "AI-powered inventory forecasting, "
                "stock monitoring and warehouse analytics."
            ),
            benefits=[
                "Reduce stock shortages",
                "Automate inventory tracking",
                "Improve demand forecasting",
            ],
        )

        prospect = await store.create_prospect(
            product_id=product["id"],
            company_name="Demo Retail Group",
            contact_title="Operations Manager",
            source_text=(
                "Demo Retail Group operates 25 retail stores "
                "and three warehouses. The company announced "
                "plans to open two additional warehouses. "
                "It is hiring inventory managers and currently "
                "uses spreadsheets for stock tracking."
            ),
        )

        bid = business["id"]
        pid = product["id"]
        prid = prospect["id"]

        workflows = [
            (
                "Business Profile",
                lambda: engine.generate_business_profile(bid),
            ),
            (
                "Product ICP",
                lambda: engine.generate_icp(pid),
            ),
            (
                "Prospect Research",
                lambda: engine.research_prospect(pid, prid),
            ),
            (
                "Buying Signals",
                lambda: engine.classify_buying_signals(
                    pid, prid
                ),
            ),
            (
                "Problem Statement",
                lambda: engine.generate_problem_statement(
                    pid, prid
                ),
            ),
            (
                "Prospect Scoring",
                lambda: engine.score_prospect(pid, prid),
            ),
            (
                "Personalized Outreach",
                lambda: engine.generate_outreach(pid, prid),
            ),
            (
                "Reply Classification",
                lambda: engine.classify_reply(
                    pid,
                    prid,
                    "Thanks for reaching out. We are interested "
                    "in inventory automation. Can you share "
                    "pricing and arrange a demonstration?",
                ),
            ),
        ]

        passed = 0
        failures = []
        total_start = time.perf_counter()

        print("\nLOCAL AI SALES INTELLIGENCE TEST")
        print("Provider: Ollama")
        print("Model: qwen3:4b")
        print("Dataset: Fictional demonstration data")

        for index, (name, workflow) in enumerate(
            workflows, start=1
        ):
            print("\n" + "=" * 60)
            print(f"[{index}/8] {name}")

            start = time.perf_counter()

            try:
                result = await workflow()

                assert isinstance(result, dict)
                assert result

                print(
                    json.dumps(
                        result,
                        indent=2,
                        ensure_ascii=False,
                    )
                )

                elapsed = time.perf_counter() - start

                print(f"PASSED | {elapsed:.2f} seconds")
                passed += 1

            except Exception as error:
                print(f"FAILED | {error}")
                failures.append(name)

        print("\n" + "=" * 60)
        print("FINAL TEST SUMMARY")
        print(f"Passed: {passed}/8")
        print(f"Failed: {len(failures)}/8")
        print(
            f"Total time: "
            f"{time.perf_counter() - total_start:.2f} seconds"
        )

        if failures:
            print("Failed workflows:", failures)

        saved = await store.get_prospect(pid, prid)

        print("\nPERSISTED PROSPECT DATA")
        print(json.dumps(saved, indent=2))

        if failures:
            raise RuntimeError(
                "Some live AI workflows failed"
            )

        print("\nLIVE AI INTELLIGENCE: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
