
import asyncio
import tempfile
import logging
from pathlib import Path
from unittest.mock import patch

from sellbird.dashboard import app


logging.basicConfig(level=logging.INFO)


async def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_dashboard.db"

        print("Using temporary database:", db_path)

        with patch("sellbird.dashboard.DB_PATH", db_path):

            async with app.router.lifespan_context(app):

                store = app.state.local_store
                worker = app.state.local_worker
                evidence = app.state.local_evidence

                assert store is not None
                print("[PASS] Local storage initialized")

                assert evidence is not None
                print("[PASS] Evidence service initialized")

                assert db_path.exists()
                print("[PASS] Temporary SQLite database created")

                assert worker.is_running
                print("[PASS] Background worker started")

                print("Worker status:", worker.status())

                business = await store.create_business(
                    name="Lifecycle Test Company",
                    description="Temporary test business",
                    industry="Software",
                )

                assert business["id"]
                print("[PASS] Database write successful")

                businesses = await store.list_businesses()

                assert len(businesses) == 1
                print("[PASS] Database read successful")

            assert not worker.is_running
            print("[PASS] Background worker stopped")

    print("\nDASHBOARD LIFECYCLE: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
