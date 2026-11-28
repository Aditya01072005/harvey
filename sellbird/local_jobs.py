import sqlite3
import json
import uuid
import logging

from sellbird.local_store import LocalStore

logger = logging.getLogger("sellbird.local_jobs")


SUPPORTED_TASKS = {
    "business_profile",
    "product_icp",
    "prospect_research",
    "buying_signals",
    "problem_statement",
    "personalized_outreach",
    "prospect_scoring",
    "reply_classification",
}

PROSPECT_TASKS = SUPPORTED_TASKS - {
    "business_profile",
    "product_icp",
}


class LocalJobQueue:

    def __init__(self, store: LocalStore):
        self.store = store

    async def enqueue(
        self,
        task: str,
        business_id: str | None = None,
        product_id: str | None = None,
        prospect_id: str | None = None,
        payload: dict | None = None,
        model: str = "qwen3:4b",
    ):
        if task not in SUPPORTED_TASKS:
            raise ValueError(f"Unsupported task: {task}")

        payload = payload or {}

        if not isinstance(payload, dict):
            raise ValueError("Payload must be a dictionary")

        if task == "business_profile":
            if not business_id:
                raise ValueError("Business ID is required")

            if product_id or prospect_id:
                raise ValueError(
                    "Business profile cannot target a product or prospect"
                )

        else:
            if not product_id:
                raise ValueError("Product ID is required")

            product = await self.store.get_product(product_id)

            if product is None:
                raise ValueError("Product not found")

            if business_id and business_id != product["business_id"]:
                raise ValueError("Product does not belong to business")

            business_id = product["business_id"]

        if business_id:
            business = await self.store.get_business(business_id)

            if business is None:
                raise ValueError("Business not found")

        if task in PROSPECT_TASKS:
            if not prospect_id:
                raise ValueError("Prospect ID is required")

            prospect = await self.store.get_prospect(
                product_id, prospect_id
            )

            if prospect is None:
                raise ValueError(
                    "Prospect does not belong to product"
                )

        elif prospect_id:
            raise ValueError("Unexpected prospect ID")

        if task == "reply_classification":
            reply = payload.get("reply_text", "")

            if not isinstance(reply, str) or not reply.strip():
                raise ValueError("Reply text is required")

        job_id = str(uuid.uuid4())

        input_json = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
        )

        async with self.store._connect() as db:
            await db.execute("BEGIN IMMEDIATE")

            try:
                async with db.execute(
                    """
                    SELECT * FROM local_ai_jobs
                    WHERE task = ?
                    AND business_id IS ?
                    AND product_id IS ?
                    AND prospect_id IS ?
                    AND status IN ('queued', 'running')
                    LIMIT 1
                    """,
                    (
                        task,
                        business_id,
                        product_id,
                        prospect_id,
                    ),
                ) as cursor:
                    existing = await cursor.fetchone()

                if existing is not None:
                    raise ValueError(
                        "This AI task is already queued or running "
                        "for the selected record. Please wait."
                    )

                await db.execute(
                    """
                    INSERT INTO local_ai_jobs (
                        id, business_id, product_id,
                        prospect_id, task, status,
                        input_json, model
                    )
                    VALUES (?, ?, ?, ?, ?, 'queued', ?, ?)
                    """,
                    (
                        job_id,
                        business_id,
                        product_id,
                        prospect_id,
                        task,
                        input_json,
                        model,
                    ),
                )

                async with db.execute(
                    """
                    SELECT * FROM local_ai_jobs
                    WHERE id = ?
                    """,
                    (job_id,),
                ) as cursor:
                    row = await cursor.fetchone()

                result = self.store._decode(row)

                await db.commit()

            except sqlite3.IntegrityError as exc:
                await db.rollback()
                raise ValueError(
                    "The selected record no longer exists "
                    "or violates a database constraint."
                ) from exc

            except BaseException:
                await db.rollback()
                raise

        logger.info(
            "Job queued id=%s task=%s",
            job_id,
            task,
        )

        return result

    async def get_job(self, job_id: str):
        return await self.store._fetch_one(
            """
            SELECT * FROM local_ai_jobs
            WHERE id = ?
            """,
            (job_id,),
        )

    async def list_jobs(
        self,
        status: str | None = None,
        limit: int = 100,
    ):
        if not 1 <= limit <= 500:
            raise ValueError("Limit must be between 1 and 500")

        if status is not None:
            if status not in {
                "queued", "running", "completed", "failed"
            }:
                raise ValueError("Invalid job status")

            return await self.store._fetch_all(
                """
                SELECT * FROM local_ai_jobs
                WHERE status = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (status, limit),
            )

        return await self.store._fetch_all(
            """
            SELECT * FROM local_ai_jobs
            ORDER BY created_at DESC, rowid DESC
            LIMIT ?
            """,
            (limit,),
        )

    async def claim_next(self):
        async with self.store._connect() as db:

            await db.execute("BEGIN IMMEDIATE")

            try:
                async with db.execute(
                    """
                    SELECT id FROM local_ai_jobs
                    WHERE status = 'queued'
                    ORDER BY created_at ASC, rowid ASC
                    LIMIT 1
                    """
                ) as cursor:
                    row = await cursor.fetchone()

                if row is None:
                    await db.commit()
                    return None

                job_id = row["id"]

                await db.execute(
                    """
                    UPDATE local_ai_jobs
                    SET status = 'running',
                        attempts = attempts + 1,
                        started_at = CURRENT_TIMESTAMP,
                        completed_at = NULL,
                        error = ''
                    WHERE id = ?
                    AND status = 'queued'
                    """,
                    (job_id,),
                )

                async with db.execute(
                    """
                    SELECT * FROM local_ai_jobs
                    WHERE id = ?
                    """,
                    (job_id,),
                ) as cursor:
                    job = await cursor.fetchone()

                await db.commit()

                return self.store._decode(job)

            except BaseException:
                await db.rollback()
                raise

    async def complete(
        self,
        job_id: str,
        result: dict,
    ):
        if not isinstance(result, dict):
            raise ValueError("Job result must be a dictionary")

        updated = await self.store._write(
            """
            UPDATE local_ai_jobs
            SET status = 'completed',
                result_json = ?,
                error = '',
                completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND status = 'running'
            """,
            (
                json.dumps(result, ensure_ascii=False),
                job_id,
            ),
        )

        return updated > 0

    async def fail(
        self,
        job_id: str,
        error: str,
    ):
        updated = await self.store._write(
            """
            UPDATE local_ai_jobs
            SET status = 'failed',
                error = ?,
                completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
            AND status = 'running'
            """,
            (str(error)[:2000], job_id),
        )

        return updated > 0

    async def retry(self, job_id: str):
        async with self.store._connect() as db:
            await db.execute("BEGIN IMMEDIATE")

            try:
                async with db.execute(
                    """
                    SELECT * FROM local_ai_jobs
                    WHERE id = ?
                    """,
                    (job_id,),
                ) as cursor:
                    job = await cursor.fetchone()

                if job is None or job["status"] != "failed":
                    raise ValueError(
                        "Only failed jobs can be retried"
                    )

                async with db.execute(
                    """
                    SELECT id FROM local_ai_jobs
                    WHERE task = ?
                    AND business_id IS ?
                    AND product_id IS ?
                    AND prospect_id IS ?
                    AND status IN ('queued', 'running')
                    AND id != ?
                    LIMIT 1
                    """,
                    (
                        job["task"],
                        job["business_id"],
                        job["product_id"],
                        job["prospect_id"],
                        job_id,
                    ),
                ) as cursor:
                    existing = await cursor.fetchone()

                if existing is not None:
                    raise ValueError(
                        "This AI task is already queued or running "
                        "for the selected record. Please wait."
                    )

                await db.execute(
                    """
                    UPDATE local_ai_jobs
                    SET status = 'queued',
                        error = '',
                        result_json = '{}',
                        started_at = NULL,
                        completed_at = NULL
                    WHERE id = ?
                    AND status = 'failed'
                    """,
                    (job_id,),
                )

                async with db.execute(
                    """
                    SELECT * FROM local_ai_jobs
                    WHERE id = ?
                    """,
                    (job_id,),
                ) as cursor:
                    row = await cursor.fetchone()

                result = self.store._decode(row)

                await db.commit()

            except BaseException:
                await db.rollback()
                raise

        return result

    async def recover_interrupted(self):
        recovered = await self.store._write(
            """
            UPDATE local_ai_jobs
            SET status = 'failed',
                error = 'Execution interrupted. Retry manually.',
                completed_at = CURRENT_TIMESTAMP
            WHERE status = 'running'
            """
        )

        if recovered:
            logger.warning(
                "Recovered %s interrupted jobs",
                recovered,
            )

        return recovered
