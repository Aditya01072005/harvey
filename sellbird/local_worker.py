
import asyncio
import logging

from sellbird.local_store import LocalStore
from sellbird.local_jobs import LocalJobQueue
from sellbird.local_intelligence import LocalIntelligence

logger = logging.getLogger("sellbird.local_worker")


class LocalJobWorker:

    def __init__(
        self,
        store: LocalStore,
        poll_interval: float = 1.0,
    ):
        if poll_interval <= 0:
            raise ValueError("Poll interval must be positive")

        self.store = store
        self.queue = LocalJobQueue(store)
        self.poll_interval = poll_interval

        self._task = None
        self._stop_event = asyncio.Event()
        self._execution_lock = asyncio.Lock()
        self._engines = {}

        self.current_job_id = None

    @property
    def is_running(self):
        return (
            self._task is not None
            and not self._task.done()
        )

    def _get_engine(self, model: str):
        if model not in self._engines:
            self._engines.clear()

            self._engines[model] = LocalIntelligence(
                store=self.store,
                model=model,
            )

        return self._engines[model]

    async def execute_job(self, job: dict):
        engine = self._get_engine(
            job["model"] or "qwen3:4b"
        )

        task = job["task"]
        business_id = job["business_id"]
        product_id = job["product_id"]
        prospect_id = job["prospect_id"]
        payload = job["input"]

        if task == "business_profile":
            return await engine.generate_business_profile(
                business_id
            )

        if task == "product_icp":
            return await engine.generate_icp(product_id)

        handlers = {
            "prospect_research": engine.research_prospect,
            "buying_signals": engine.classify_buying_signals,
            "problem_statement": engine.generate_problem_statement,
            "personalized_outreach": engine.generate_outreach,
            "prospect_scoring": engine.score_prospect,
        }

        if task in handlers:
            return await handlers[task](
                product_id,
                prospect_id,
            )

        if task == "reply_classification":
            return await engine.classify_reply(
                product_id,
                prospect_id,
                payload["reply_text"],
            )

        raise ValueError(f"Unsupported job task: {task}")

    async def run_once(self):
        async with self._execution_lock:

            job = await self.queue.claim_next()

            if job is None:
                return False

            job_id = job["id"]
            self.current_job_id = job_id

            logger.info(
                "Job started id=%s task=%s attempt=%s",
                job_id,
                job["task"],
                job["attempts"],
            )

            try:
                result = await self.execute_job(job)

                updated = await self.queue.complete(
                    job_id,
                    result,
                )

                if updated:
                    logger.info(
                        "Job completed id=%s task=%s",
                        job_id,
                        job["task"],
                    )
                else:
                    logger.warning(
                        "Job no longer running id=%s",
                        job_id,
                    )

            except asyncio.CancelledError:
                await self.queue.fail(
                    job_id,
                    "Worker stopped during execution. Retry manually.",
                )

                logger.warning(
                    "Job interrupted id=%s",
                    job_id,
                )

                raise

            except Exception as exc:
                await self.queue.fail(
                    job_id,
                    str(exc),
                )

                logger.error(
                    "Job failed id=%s task=%s error=%s",
                    job_id,
                    job["task"],
                    exc,
                )

            finally:
                self.current_job_id = None

            return True

    async def _run_loop(self):
        logger.info("Local AI worker started")

        try:
            while not self._stop_event.is_set():

                try:
                    processed = await self.run_once()

                    if processed:
                        continue

                except asyncio.CancelledError:
                    raise

                except Exception:
                    logger.exception(
                        "Local worker queue error"
                    )

                try:
                    await asyncio.wait_for(
                        self._stop_event.wait(),
                        timeout=self.poll_interval,
                    )

                except asyncio.TimeoutError:
                    pass

        finally:
            logger.info("Local AI worker stopped")

    async def start(self):
        if self.is_running:
            return False

        await self.store.init_db()

        await self.queue.recover_interrupted()

        self._stop_event.clear()

        self._task = asyncio.create_task(
            self._run_loop(),
            name="harvey-local-ai-worker",
        )

        return True

    async def stop(self, timeout: float = 10.0):
        self._stop_event.set()

        task = self._task

        if task is None:
            return

        try:
            await asyncio.wait_for(
                asyncio.shield(task),
                timeout=timeout,
            )

        except asyncio.TimeoutError:
            task.cancel()

            try:
                await task

            except asyncio.CancelledError:
                pass

        finally:
            self._task = None
            self._engines.clear()

    def status(self):
        return {
            "running": self.is_running,
            "current_job_id": self.current_job_id,
            "poll_interval": self.poll_interval,
            "execution_mode": "sequential",
            "inference_provider": "ollama",
        }
