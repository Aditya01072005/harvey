
import asyncio
import sqlite3
import tempfile
from pathlib import Path

from sellbird.state import StateManager
from contextlib import closing


async def main():
    with tempfile.TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")

        state = StateManager(db_path=db_path)
        await state.init_db()

        # Verify repeated initialization is safe.
        await state.init_db()

        expected = {
            "local_businesses",
            "local_products",
            "local_product_icps",
            "local_product_prospects",
            "local_ai_jobs",
            "local_evidence_chunks",
        }

        with closing(sqlite3.connect(db_path)) as db:
            version = db.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            tables = {
                row[0]
                for row in db.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table'"
                )
            }

            print("Schema version:", version)

            for table in sorted(expected):
                print(
                    table,
                    "PASSED" if table in tables else "FAILED"
                )

            assert version == 26
            assert expected.issubset(tables)

            print("\nMULTI-PRODUCT SCHEMA: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
