
import asyncio
import json
import logging
import sys
import tempfile
import time

from pathlib import Path

from sellbird.local_store import LocalStore
from sellbird.local_worker import LocalJobWorker


logging.basicConfig(
    level=logging.INFO,
    format="%(levelname)s | %(message)s",
    stream=sys.stdout,
)


async def main():

    with tempfile.TemporaryDirectory() as directory:

        store = LocalStore(
            str(Path(directory) / "live_worker.db")
        )

        await store.init_db()

        business = await store.create_business(
            name="Demo AI Solutions",
            description=(
                "Develops inventory forecasting and "
                "warehouse automation software for retailers."
            ),
            industry="Enterprise Software",
        )

        product = await store.create_product(
            business_id=business["id"],
            name="Inventory AI",
            description=(
                "AI-powered inventory forecasting, "
                "stock tracking and warehouse analytics."
            ),
            benefits=[
                "Automated stock tracking",
                "Improved inventory forecasting",
                "Warehouse visibility",
            ],
        )

        worker = LocalJobWorker(
            store,
            poll_interval=0.5,
        )

        print("\n=== ENQUEUE LIVE AI JOBS ===")

        first = await worker.queue.enqueue(
            task="business_profile",
            business_id=business["id"],
        )

        second = await worker.queue.enqueue(
            task="product_icp",
            product_id=product["id"],
        )

        job_ids = [
            first["id"],
            second["id"],
        ]

        print("Business profile:", first["status"])
        print("Product ICP:", second["status"])

        assert first["status"] == "queued"
        assert second["status"] == "queued"

        print("\n=== START BACKGROUND WORKER ===")

        started = time.perf_counter()

        await worker.start()

        previous_status = {}

        try:
            while True:

                jobs = [
                    await worker.queue.get_job(job_id)
                    for job_id in job_ids
                ]

                for job in jobs:

                    status = job["status"]

                    if previous_status.get(job["id"]) != status:

                        print(
                            f"{job['task']}: {status}"
                        )

                        previous_status[job["id"]] = status

                running = [
                    job for job in jobs
                    if job["status"] == "running"
                ]

                assert len(running) <= 1

                if all(
                    job["status"] in {
                        "completed", "failed"
                    }
                    for job in jobs
                ):
                    break

                if time.perf_counter() - started > 300:
                    raise TimeoutError(
                        "Live worker test exceeded 300 seconds"
                    )

                await asyncio.sleep(0.5)

        finally:
            await worker.stop()

        print("\n=== JOB RESULTS ===")

        for job_id in job_ids:

            job = await worker.queue.get_job(job_id)

            print(json.dumps(
                job,
                indent=2,
                ensure_ascii=False,
            ))

            assert job["status"] == "completed", job["error"]
            assert job["attempts"] == 1
            assert job["result"]

        print("\n=== DATABASE VERIFICATION ===")

        saved_business = await store.get_business(
            business["id"]
        )

        saved_icp = await store.get_icp(
            product["id"]
        )

        assert saved_business["profile"]
        assert saved_icp is not None
        assert saved_icp["profile"]

        print("Business profile persisted: PASSED")
        print("Product ICP persisted: PASSED")

        assert not worker.is_running

        print("Worker shutdown: PASSED")

        elapsed = time.perf_counter() - started

        print(f"Total execution time: {elapsed:.2f}s")

        print("\nLIVE BACKGROUND WORKER: PASSED")


if __name__ == "__main__":
    asyncio.run(main())
