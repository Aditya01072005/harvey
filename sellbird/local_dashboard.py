
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from sellbird import dashboard as dash
from sellbird.dashboard_auth import DashboardGuard
from sellbird.local_api import router
from sellbird.hardware import get_hardware_report


WEB_DIR = Path(__file__).resolve().parent / "web"

app = FastAPI(
    title="Harvey Local AI Sales Agent",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=dash.dashboard_lifespan,
)

app.add_middleware(
    DashboardGuard,
    store=dash.token_store,
)

app.include_router(router)


@app.get("/api/local/hardware")
async def hardware():
    return await get_hardware_report()


@app.get("/api/instance")
async def instance():
    return {"instance": dash.INSTANCE_ID}


@app.get("/")
async def home():
    return FileResponse(
        WEB_DIR / "local.html"
    )


app.mount(
    "/static",
    StaticFiles(directory=WEB_DIR),
    name="static",
)


def main():
    import uvicorn

    host = "127.0.0.1"
    port = 5555

    url = dash.dashboard_url(host, port)

    print("\nHarvey Local AI Sales Agent")
    print("Inference: Ollama")
    print("Storage: SQLite")
    print("Outreach: Draft only")
    print("Legacy external integrations: Not exposed")
    print(f"\nOpen this private link:\n{url}\n")

    uvicorn.run(
        app,
        host=host,
        port=port,
        workers=1,
        proxy_headers=False,
        server_header=False,
        date_header=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
