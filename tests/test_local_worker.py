
import asyncio

import pytest
from unittest.mock import AsyncMock, MagicMock

from sellbird.local_store import LocalStore
from sellbird.local_worker import LocalJobWorker


async def setup_worker(tmp_path):
    store = LocalStore(str(tmp_path / "worker.db"))
    await store.init_db()

    business = await store.create_business(
        name="Demo AI Solutions"
    )

    product = await store.create_product(
        business_id=business["id"],
        name="Inventory AI",
        description="Inventory forecasting software",
    )

    prospect = await store.create_prospect(
        product_id=product["id"],
        company_name="Demo Retail",
    )

    worker = LocalJobWorker(
        store,
        poll_interval=0.05,
    )

    return worker, business, product, prospect


@pytest.mark.asyncio
async def test_empty_queue(tmp_path):
    worker, _, _, _ = await setup_worker(tmp_path)

    assert await worker.run_once() is False


@pytest.mark.asyncio
async def test_successful_execution(tmp_path):
    worker, business, _, _ = await setup_worker(tmp_path)

    job = await worker.queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    worker.execute_job = AsyncMock(
        return_value={"summary": "Demo business"}
    )

    assert await worker.run_once() is True

    saved = await worker.queue.get_job(job["id"])

    assert saved["status"] == "completed"
    assert saved["result"]["summary"] == "Demo business"
    assert saved["attempts"] == 1
    assert worker.current_job_id is None


@pytest.mark.asyncio
async def test_failed_execution(tmp_path):
    worker, business, _, _ = await setup_worker(tmp_path)

    job = await worker.queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    worker.execute_job = AsyncMock(
        side_effect=RuntimeError("Ollama unavailable")
    )

    assert await worker.run_once() is True

    saved = await worker.queue.get_job(job["id"])

    assert saved["status"] == "failed"
    assert "Ollama unavailable" in saved["error"]
    assert worker.current_job_id is None


@pytest.mark.asyncio
async def test_sequential_execution(tmp_path):
    worker, business, _, _ = await setup_worker(tmp_path)

    for i in range(3):
        test_business = await worker.queue.store.create_business(
            name=f"Sequential Test Business {i}"
        )

        await worker.queue.enqueue(
            "business_profile",
            business_id=test_business["id"],
        )

    active = 0
    max_active = 0

    async def execute(job):
        nonlocal active, max_active

        active += 1
        max_active = max(max_active, active)

        await asyncio.sleep(0.05)

        active -= 1

        return {"success": True}

    worker.execute_job = execute

    await asyncio.gather(
        worker.run_once(),
        worker.run_once(),
        worker.run_once(),
    )

    assert max_active == 1

    completed = await worker.queue.list_jobs(
        status="completed"
    )

    assert len(completed) == 3


@pytest.mark.asyncio
async def test_worker_start_stop(tmp_path):
    worker, _, _, _ = await setup_worker(tmp_path)

    assert await worker.start() is True
    assert worker.is_running
    assert await worker.start() is False

    await worker.stop()

    assert not worker.is_running


@pytest.mark.asyncio
async def test_background_processing(tmp_path):
    worker, business, _, _ = await setup_worker(tmp_path)

    job = await worker.queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    worker.execute_job = AsyncMock(
        return_value={"success": True}
    )

    await worker.start()

    try:
        for _ in range(100):
            saved = await worker.queue.get_job(job["id"])

            if saved["status"] == "completed":
                break

            await asyncio.sleep(0.05)

        assert saved["status"] == "completed"

    finally:
        await worker.stop()


@pytest.mark.asyncio
async def test_startup_recovery(tmp_path):
    worker, business, _, _ = await setup_worker(tmp_path)

    job = await worker.queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    await worker.queue.claim_next()

    await worker.start()

    try:
        saved = await worker.queue.get_job(job["id"])

        assert saved["status"] == "failed"
        assert "interrupted" in saved["error"].lower()

    finally:
        await worker.stop()


@pytest.mark.asyncio
async def test_cancelled_job(tmp_path):
    worker, business, _, _ = await setup_worker(tmp_path)

    job = await worker.queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    started = asyncio.Event()

    async def slow_execution(job):
        started.set()
        await asyncio.sleep(60)
        return {"success": True}

    worker.execute_job = slow_execution

    await worker.start()

    try:
        await asyncio.wait_for(
            started.wait(),
            timeout=5,
        )

    finally:
        await worker.stop(timeout=0.1)

    saved = await worker.queue.get_job(job["id"])

    assert saved["status"] == "failed"
    assert "stopped" in saved["error"].lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "task,method,scope",
    [
        (
            "business_profile",
            "generate_business_profile",
            "business",
        ),
        ("product_icp", "generate_icp", "product"),
        (
            "prospect_research",
            "research_prospect",
            "prospect",
        ),
        (
            "buying_signals",
            "classify_buying_signals",
            "prospect",
        ),
        (
            "problem_statement",
            "generate_problem_statement",
            "prospect",
        ),
        (
            "personalized_outreach",
            "generate_outreach",
            "prospect",
        ),
        (
            "prospect_scoring",
            "score_prospect",
            "prospect",
        ),
        (
            "reply_classification",
            "classify_reply",
            "reply",
        ),
    ],
)
async def test_workflow_dispatch(
    tmp_path, task, method, scope
):
    worker, business, product, prospect = (
        await setup_worker(tmp_path)
    )

    engine = MagicMock()

    handler = AsyncMock(
        return_value={"success": True}
    )

    setattr(engine, method, handler)

    worker._get_engine = MagicMock(
        return_value=engine
    )

    kwargs = {"task": task}

    if scope == "business":
        kwargs["business_id"] = business["id"]
        expected_args = (business["id"],)

    elif scope == "product":
        kwargs["product_id"] = product["id"]
        expected_args = (product["id"],)

    else:
        kwargs["product_id"] = product["id"]
        kwargs["prospect_id"] = prospect["id"]

        expected_args = (
            product["id"],
            prospect["id"],
        )

        if scope == "reply":
            reply = "Please share pricing."

            kwargs["payload"] = {
                "reply_text": reply
            }

            expected_args += (reply,)

    job = await worker.queue.enqueue(**kwargs)

    await worker.run_once()

    handler.assert_awaited_once_with(
        *expected_args
    )

    saved = await worker.queue.get_job(job["id"])

    assert saved["status"] == "completed"


@pytest.mark.asyncio
async def test_worker_status(tmp_path):
    worker, _, _, _ = await setup_worker(tmp_path)

    status = worker.status()

    assert status["running"] is False
    assert status["current_job_id"] is None
    assert status["execution_mode"] == "sequential"
    assert status["inference_provider"] == "ollama"
