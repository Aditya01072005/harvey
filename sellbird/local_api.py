from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ConfigDict

from sellbird.local_store import LocalStore
from sellbird.local_jobs import LocalJobQueue
from sellbird.local_worker import LocalJobWorker

router = APIRouter(
    prefix="/api/local",
    tags=["Local Sales Intelligence"],
)


# =========================
# Request schemas
# =========================

class LocalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BusinessCreate(LocalRequest):
    name: str = Field(min_length=1, max_length=200)
    website: str = Field(default="", max_length=2048)
    description: str = Field(default="", max_length=10000)
    industry: str = Field(default="", max_length=200)


class ProductCreate(LocalRequest):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    pricing: str = Field(default="", max_length=1000)
    benefits: list[str] = Field(default_factory=list, max_length=30)


class ProspectCreate(LocalRequest):
    company_name: str = Field(min_length=1, max_length=200)
    website: str = Field(default="", max_length=2048)
    contact_name: str = Field(default="", max_length=200)
    contact_title: str = Field(default="", max_length=200)
    contact_email: str = Field(default="", max_length=320)
    source_text: str = Field(default="", max_length=30000)
    source_url: str = Field(default="", max_length=2048)


# =========================
# Application helpers
# =========================

def get_store(request: Request) -> LocalStore:
    store = getattr(request.app.state, "local_store", None)

    if store is None:
        raise HTTPException(
            status_code=503,
            detail="Local intelligence service is not initialized",
        )

    return store


def get_worker(request: Request) -> LocalJobWorker:
    worker = getattr(request.app.state, "local_worker", None)

    if worker is None:
        raise HTTPException(
            status_code=503,
            detail="Local AI worker is not initialized",
        )

    return worker


async def require_business(store, business_id):
    business = await store.get_business(business_id)

    if business is None:
        raise HTTPException(404, "Business not found")

    return business


async def require_product(store, product_id):
    product = await store.get_product(product_id)

    if product is None:
        raise HTTPException(404, "Product not found")

    return product


async def require_prospect(store, product_id, prospect_id):
    prospect = await store.get_prospect(
        product_id, prospect_id
    )

    if prospect is None:
        raise HTTPException(
            404, "Prospect not found for this product"
        )

    return prospect


# =========================
# Business endpoints
# =========================

@router.post("/businesses", status_code=201)
async def create_business(
    body: BusinessCreate,
    request: Request,
):
    store = get_store(request)

    try:
        return await store.create_business(
            **body.model_dump()
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/businesses")
async def list_businesses(request: Request):
    return await get_store(request).list_businesses()


@router.get("/businesses/{business_id}")
async def get_business(
    business_id: str,
    request: Request,
):
    return await require_business(
        get_store(request), business_id
    )


# =========================
# Product endpoints
# =========================

@router.post(
    "/businesses/{business_id}/products",
    status_code=201,
)
async def create_product(
    business_id: str,
    body: ProductCreate,
    request: Request,
):
    store = get_store(request)

    await require_business(store, business_id)

    try:
        return await store.create_product(
            business_id=business_id,
            **body.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/businesses/{business_id}/products")
async def list_products(
    business_id: str,
    request: Request,
):
    store = get_store(request)

    await require_business(store, business_id)

    return await store.list_products(business_id)


@router.get("/products/{product_id}")
async def get_product(
    product_id: str,
    request: Request,
):
    return await require_product(
        get_store(request), product_id
    )


@router.get("/products/{product_id}/icp")
async def get_product_icp(
    product_id: str,
    request: Request,
):
    store = get_store(request)

    await require_product(store, product_id)

    return {
        "product_id": product_id,
        "icp": await store.get_icp(product_id),
    }


# =========================
# Prospect endpoints
# =========================

@router.post(
    "/products/{product_id}/prospects",
    status_code=201,
)
async def create_prospect(
    product_id: str,
    body: ProspectCreate,
    request: Request,
):
    store = get_store(request)

    await require_product(store, product_id)

    try:
        return await store.create_prospect(
            product_id=product_id,
            **body.model_dump(),
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/products/{product_id}/prospects")
async def list_prospects(
    product_id: str,
    request: Request,
):
    store = get_store(request)

    await require_product(store, product_id)

    return await store.list_prospects(product_id)


@router.get(
    "/products/{product_id}/prospects/{prospect_id}"
)
async def get_prospect(
    product_id: str,
    prospect_id: str,
    request: Request,
):
    return await require_prospect(
        get_store(request),
        product_id,
        prospect_id,
    )



# =========================
# AI job request schema
# =========================

class JobCreate(LocalRequest):
    task: str = Field(min_length=1, max_length=100)
    business_id: str | None = None
    product_id: str | None = None
    prospect_id: str | None = None
    reply_text: str = Field(default="", max_length=10000)
    model: str = Field(default="qwen3:4b", max_length=100)


# =========================
# AI job endpoints
# =========================

@router.post("/jobs", status_code=202)
async def enqueue_job(
    body: JobCreate,
    request: Request,
):
    from sellbird.config import BrainConfig

    worker = get_worker(request)

    if not worker.is_running:
        raise HTTPException(
            503, "Local AI worker is not running"
        )

    try:
        BrainConfig(
            provider="ollama",
            model=body.model,
        )

        payload = {}

        if body.task == "reply_classification":
            payload["reply_text"] = body.reply_text

        return await worker.queue.enqueue(
            task=body.task,
            business_id=body.business_id,
            product_id=body.product_id,
            prospect_id=body.prospect_id,
            payload=payload,
            model=body.model,
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/jobs")
async def list_jobs(
    request: Request,
    status: str | None = None,
    limit: int = 100,
):
    worker = get_worker(request)

    try:
        return await worker.queue.list_jobs(
            status=status,
            limit=limit,
        )

    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: str,
    request: Request,
):
    worker = get_worker(request)

    job = await worker.queue.get_job(job_id)

    if job is None:
        raise HTTPException(404, "Job not found")

    return job


@router.post("/jobs/{job_id}/retry", status_code=202)
async def retry_job(
    job_id: str,
    request: Request,
):
    worker = get_worker(request)

    if not worker.is_running:
        raise HTTPException(
            503, "Local AI worker is not running"
        )

    job = await worker.queue.get_job(job_id)

    if job is None:
        raise HTTPException(404, "Job not found")

    try:
        return await worker.queue.retry(job_id)

    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


# =========================
# Worker status
# =========================

@router.get("/worker/status")
async def worker_status(request: Request):
    worker = get_worker(request)

    return worker.status()


@router.get("/tasks")
async def supported_tasks():
    from sellbird.local_jobs import SUPPORTED_TASKS

    return {
        "tasks": sorted(SUPPORTED_TASKS),
        "provider": "ollama",
        "default_model": "qwen3:4b",
        "execution_mode": "sequential",
    }


# =========================
# Research and evidence schemas
# =========================

from sellbird.local_research import LocalResearchCollector
from sellbird.local_evidence import LocalEvidenceStore
from sellbird.local_embeddings import EmbeddingError


class ResearchCreate(LocalRequest):
    url: str = Field(default="", max_length=2048)


class EvidenceCreate(LocalRequest):
    text: str = Field(min_length=1, max_length=30000)
    source_url: str = Field(default="", max_length=2048)


class EvidenceSearch(LocalRequest):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=3, ge=1, le=20)


def get_evidence(request: Request) -> LocalEvidenceStore:
    evidence = getattr(
        request.app.state, "local_evidence", None
    )

    if evidence is None:
        raise HTTPException(
            503, "Local evidence service is not initialized"
        )

    return evidence


# =========================
# Public website research
# =========================

@router.post(
    "/products/{product_id}/prospects/{prospect_id}/research"
)
async def collect_prospect_research(
    product_id: str,
    prospect_id: str,
    body: ResearchCreate,
    request: Request,
):
    store = get_store(request)

    prospect = await require_prospect(
        store, product_id, prospect_id
    )

    url = body.url.strip() or prospect.get("website", "")

    if not url:
        raise HTTPException(400, "Website URL is required")

    collector = LocalResearchCollector(
        store=store,
        evidence=get_evidence(request),
    )

    try:
        result = await collector.collect_prospect(
            product_id=product_id,
            prospect_id=prospect_id,
            url=url,
        )

        return {
            "success": True,
            "mode": "online_research",
            "result": result,
        }

    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    except EmbeddingError as exc:
        raise HTTPException(503, str(exc)) from exc

    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


# =========================
# Offline evidence import
# =========================

@router.post(
    "/products/{product_id}/prospects/{prospect_id}/evidence"
)
async def import_prospect_evidence(
    product_id: str,
    prospect_id: str,
    body: EvidenceCreate,
    request: Request,
):
    store = get_store(request)

    await require_prospect(
        store, product_id, prospect_id
    )

    text = body.text.strip()

    if not text:
        raise HTTPException(400, "Evidence text is required")

    evidence = get_evidence(request)

    try:
        result = await evidence.index_text(
            product_id=product_id,
            prospect_id=prospect_id,
            text=text,
            source_url=body.source_url,
        )

        await store.update_prospect(
            product_id,
            prospect_id,
            source_text=text,
            source_url=body.source_url,
        )

        return {
            "success": True,
            "mode": "offline_import",
            "indexing": result,
        }

    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    except EmbeddingError as exc:
        raise HTTPException(503, str(exc)) from exc


# =========================
# Local semantic search
# =========================

@router.post(
    "/products/{product_id}/prospects/{prospect_id}/evidence/search"
)
async def search_prospect_evidence(
    product_id: str,
    prospect_id: str,
    body: EvidenceSearch,
    request: Request,
):
    store = get_store(request)

    await require_prospect(
        store, product_id, prospect_id
    )

    evidence = get_evidence(request)

    try:
        results = await evidence.search(
            product_id=product_id,
            prospect_id=prospect_id,
            query=body.query,
            top_k=body.top_k,
        )

        return {
            "query": body.query,
            "mode": "local_semantic_search",
            "count": len(results),
            "results": results,
        }

    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    except EmbeddingError as exc:
        raise HTTPException(503, str(exc)) from exc


# =========================
# Evidence status
# =========================

@router.get(
    "/products/{product_id}/prospects/{prospect_id}/evidence/status"
)
async def prospect_evidence_status(
    product_id: str,
    prospect_id: str,
    request: Request,
):
    store = get_store(request)

    prospect = await require_prospect(
        store, product_id, prospect_id
    )

    evidence = get_evidence(request)

    count = await evidence.count(
        product_id=product_id,
        prospect_id=prospect_id,
    )

    return {
        "product_id": product_id,
        "prospect_id": prospect_id,
        "indexed_chunks": count,
        "cached_text_available": bool(
            prospect.get("source_text", "").strip()
        ),
        "cached_characters": len(
            prospect.get("source_text", "")
        ),
        "source_url": prospect.get("source_url", ""),
        "offline_ready": count > 0 and bool(
            prospect.get("source_text", "").strip()
        ),
    }


# =========================
# Deletion safeguards
# =========================

async def ensure_no_active_jobs(store, field, value):
    allowed_fields = {
        "business_id",
        "product_id",
        "prospect_id",
    }

    if field not in allowed_fields:
        raise ValueError("Invalid job scope")

    row = await store._fetch_one(
        f"""
        SELECT COUNT(*) AS total
        FROM local_ai_jobs
        WHERE {field} = ?
        AND status IN ('queued', 'running')
        """,
        (value,),
    )

    if row and row["total"] > 0:
        raise HTTPException(
            409,
            "Related AI jobs are queued or running. "
            "Wait for them to finish before deleting.",
        )


# =========================
# Delete business
# =========================

@router.delete("/businesses/{business_id}")
async def delete_business(
    business_id: str,
    request: Request,
):
    store = get_store(request)

    await require_business(store, business_id)

    await ensure_no_active_jobs(
        store, "business_id", business_id
    )

    try:
        deleted = await store.delete_business(
            business_id
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

    if not deleted:
        raise HTTPException(404, "Business not found")

    return {
        "success": True,
        "deleted_id": business_id,
        "type": "business",
    }


# =========================
# Delete product
# =========================

@router.delete(
    "/businesses/{business_id}/products/{product_id}"
)
async def delete_product(
    business_id: str,
    product_id: str,
    request: Request,
):
    store = get_store(request)

    await require_business(store, business_id)

    product = await require_product(
        store, product_id
    )

    if product["business_id"] != business_id:
        raise HTTPException(
            404, "Product not found for this business"
        )

    await ensure_no_active_jobs(
        store, "product_id", product_id
    )

    try:
        deleted = await store.delete_product(
            business_id, product_id
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

    if not deleted:
        raise HTTPException(404, "Product not found")

    return {
        "success": True,
        "deleted_id": product_id,
        "type": "product",
    }


# =========================
# Delete prospect
# =========================

@router.delete(
    "/products/{product_id}/prospects/{prospect_id}"
)
async def delete_prospect(
    product_id: str,
    prospect_id: str,
    request: Request,
):
    store = get_store(request)

    await require_prospect(
        store, product_id, prospect_id
    )

    await ensure_no_active_jobs(
        store, "prospect_id", prospect_id
    )

    try:
        deleted = await store.delete_prospect(
            product_id, prospect_id
        )
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc

    if not deleted:
        raise HTTPException(404, "Prospect not found")

    return {
        "success": True,
        "deleted_id": prospect_id,
        "type": "prospect",
    }
