
import asyncio

import pytest

from sellbird.local_store import LocalStore
from sellbird.local_jobs import LocalJobQueue


async def setup_queue(tmp_path):
    store = LocalStore(str(tmp_path / "jobs.db"))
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

    queue = LocalJobQueue(store)

    return store, queue, business, product, prospect


@pytest.mark.asyncio
async def test_enqueue_job(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    job = await queue.enqueue(
        task="business_profile",
        business_id=business["id"],
    )

    assert job["status"] == "queued"
    assert job["attempts"] == 0
    assert job["model"] == "qwen3:4b"
    assert job["task"] == "business_profile"


@pytest.mark.asyncio
async def test_claim_and_complete(tmp_path):
    _, queue, _, product, _ = await setup_queue(tmp_path)

    job = await queue.enqueue(
        task="product_icp",
        product_id=product["id"],
    )

    claimed = await queue.claim_next()

    assert claimed["id"] == job["id"]
    assert claimed["status"] == "running"
    assert claimed["attempts"] == 1

    assert await queue.complete(
        job["id"],
        {"industries": ["Retail"]},
    )

    completed = await queue.get_job(job["id"])

    assert completed["status"] == "completed"
    assert completed["result"]["industries"] == ["Retail"]
    assert completed["completed_at"] is not None


@pytest.mark.asyncio
async def test_failure_and_retry(tmp_path):
    _, queue, _, product, _ = await setup_queue(tmp_path)

    job = await queue.enqueue(
        task="product_icp",
        product_id=product["id"],
    )

    await queue.claim_next()

    assert await queue.fail(
        job["id"], "Ollama unavailable"
    )

    failed = await queue.get_job(job["id"])

    assert failed["status"] == "failed"
    assert failed["error"] == "Ollama unavailable"

    retried = await queue.retry(job["id"])

    assert retried["status"] == "queued"
    assert retried["error"] == ""

    claimed = await queue.claim_next()

    assert claimed["attempts"] == 2


@pytest.mark.asyncio
async def test_fifo_order(tmp_path):
    store, queue, business, _, _ = await setup_queue(tmp_path)

    second_business = await store.create_business(
        name="Second Test Business"
    )

    first = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    second = await queue.enqueue(
        "business_profile",
        business_id=second_business["id"],
    )

    claimed = await queue.claim_next()
    assert claimed["id"] == first["id"]

    await queue.complete(first["id"], {"ok": True})

    claimed = await queue.claim_next()
    assert claimed["id"] == second["id"]


@pytest.mark.asyncio
async def test_atomic_claim(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    results = await asyncio.gather(
        queue.claim_next(),
        queue.claim_next(),
    )

    claimed = [job for job in results if job is not None]

    assert len(claimed) == 1


@pytest.mark.asyncio
async def test_interrupted_recovery(tmp_path):
    store, queue, business, _, _ = await setup_queue(tmp_path)

    job = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    await queue.claim_next()

    restarted_queue = LocalJobQueue(store)

    recovered = await restarted_queue.recover_interrupted()

    assert recovered == 1

    failed = await restarted_queue.get_job(job["id"])

    assert failed["status"] == "failed"
    assert "interrupted" in failed["error"].lower()


@pytest.mark.asyncio
async def test_persistence(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    job = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    reopened_store = LocalStore(str(tmp_path / "jobs.db"))
    await reopened_store.init_db()

    reopened_queue = LocalJobQueue(reopened_store)

    saved = await reopened_queue.get_job(job["id"])

    assert saved["id"] == job["id"]
    assert saved["status"] == "queued"


@pytest.mark.asyncio
async def test_cross_product_isolation(tmp_path):
    store, queue, business, _, prospect = await setup_queue(
        tmp_path
    )

    other_product = await store.create_product(
        business_id=business["id"],
        name="Marketing AI",
        description="Marketing analytics",
    )

    with pytest.raises(ValueError):
        await queue.enqueue(
            task="prospect_research",
            product_id=other_product["id"],
            prospect_id=prospect["id"],
        )


@pytest.mark.asyncio
async def test_invalid_task(tmp_path):
    _, queue, _, _, _ = await setup_queue(tmp_path)

    with pytest.raises(ValueError):
        await queue.enqueue("invalid_task")


@pytest.mark.asyncio
async def test_missing_reply_text(tmp_path):
    _, queue, _, product, prospect = await setup_queue(tmp_path)

    with pytest.raises(ValueError):
        await queue.enqueue(
            task="reply_classification",
            product_id=product["id"],
            prospect_id=prospect["id"],
        )


@pytest.mark.asyncio
async def test_list_jobs(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    jobs = await queue.list_jobs(status="queued")

    assert len(jobs) == 1
    assert jobs[0]["status"] == "queued"

    assert await queue.list_jobs(status="completed") == []


@pytest.mark.asyncio
async def test_invalid_state_transition(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    job = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    assert not await queue.complete(
        job["id"], {"ok": True}
    )

    assert not await queue.fail(
        job["id"], "Unexpected error"
    )

    with pytest.raises(ValueError):
        await queue.retry(job["id"])

    saved = await queue.get_job(job["id"])

    assert saved["status"] == "queued"


@pytest.mark.asyncio
async def test_duplicate_queued_job_rejected(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    with pytest.raises(ValueError, match="already queued or running"):
        await queue.enqueue(
            "business_profile",
            business_id=business["id"],
        )

    jobs = await queue.list_jobs(status="queued")
    assert len(jobs) == 1


@pytest.mark.asyncio
async def test_duplicate_running_job_rejected(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    job = await queue.claim_next()

    with pytest.raises(ValueError, match="already queued or running"):
        await queue.enqueue(
            "business_profile",
            business_id=business["id"],
        )

    await queue.complete(job["id"], {"ok": True})

    new_job = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    assert new_job["id"] != job["id"]


@pytest.mark.asyncio
async def test_concurrent_duplicate_jobs_rejected(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    results = await asyncio.gather(
        queue.enqueue(
            "business_profile",
            business_id=business["id"],
        ),
        queue.enqueue(
            "business_profile",
            business_id=business["id"],
        ),
        return_exceptions=True,
    )

    assert sum(isinstance(r, dict) for r in results) == 1
    assert sum(isinstance(r, ValueError) for r in results) == 1

    jobs = await queue.list_jobs(status="queued")
    assert len(jobs) == 1


@pytest.mark.asyncio
async def test_retry_duplicate_active_job_rejected(tmp_path):
    _, queue, business, _, _ = await setup_queue(tmp_path)

    first = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    await queue.claim_next()
    await queue.fail(first["id"], "Test failure")

    second = await queue.enqueue(
        "business_profile",
        business_id=business["id"],
    )

    with pytest.raises(ValueError, match="already queued or running"):
        await queue.retry(first["id"])

    failed_job = await queue.get_job(first["id"])
    assert failed_job["status"] == "failed"

    await queue.claim_next()
    await queue.complete(second["id"], {"ok": True})

    retried = await queue.retry(first["id"])
    assert retried["status"] == "queued"
