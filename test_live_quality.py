
import asyncio
import json
import logging
import tempfile
import sys

from pathlib import Path

from sellbird.local_store import LocalStore
from sellbird.local_intelligence import LocalIntelligence


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
    stream=sys.stdout,
)


async def main():

    with tempfile.TemporaryDirectory() as tmp:

        store = LocalStore(
            db_path=str(Path(tmp) / "quality_test.db")
        )

        await store.init_db()

        engine = LocalIntelligence(
            store=store,
            model="qwen3:4b",
        )

        business = await store.create_business(
            name="Demo AI Solutions",
            description="AI-powered inventory management software",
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
                "Automate inventory tracking",
                "Improve demand forecasting",
                "Reduce stock shortages",
            ],
        )

        await store.save_icp(
            product["id"],
            {
                "industries": [
                    "Retail",
                    "Logistics",
                    "Warehousing",
                ],
                "company_size": "Medium to large",
                "decision_makers": [
                    "Operations Manager",
                    "Supply Chain Manager",
                ],
                "pain_points": [
                    "Manual stock tracking",
                    "Inventory forecasting",
                ],
                "buying_signals": [
                    "Warehouse expansion",
                    "Inventory hiring",
                    "Spreadsheet-based operations",
                ],
            },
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

        product_id = product["id"]
        prospect_id = prospect["id"]

        print("\n[1/3] BUYING SIGNALS")

        signals = await engine.classify_buying_signals(
            product_id, prospect_id
        )

        print(json.dumps(signals, indent=2))

        print("\n[2/3] PROBLEM STATEMENT")

        problem = await engine.generate_problem_statement(
            product_id, prospect_id
        )

        print(json.dumps(problem, indent=2))

        print("\n[3/3] PROSPECT SCORING")

        scoring = await engine.score_prospect(
            product_id, prospect_id
        )

        print(json.dumps(scoring, indent=2))

        checks = {
            "Non-empty buying signals": bool(
                signals["signals"]
            ),
            "Supporting evidence": bool(
                signals["evidence"]
            ),
            "Non-empty problem statement": bool(
                problem["problem_statement"].strip()
            ),
            "Positive prospect score": (
                0 < scoring["score"] <= 100
            ),
            "Score reasoning": bool(
                scoring["reasoning"].strip()
            ),
        }

        print("\nQUALITY TEST SUMMARY")

        for name, passed in checks.items():
            print(
                f"{name}: "
                f"{'PASSED' if passed else 'FAILED'}"
            )

        if not all(checks.values()):
            raise RuntimeError(
                "One or more quality checks failed"
            )

        print("\nLIVE QUALITY TEST: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
