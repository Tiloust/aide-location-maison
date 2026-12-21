from __future__ import annotations
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from . import seed
from .config import ROOT, get_settings
from .db import init_db, session_scope
from .routers import api
from .security import GuardMiddleware
from .services import scheduler

try:
    from .mcp_server import mcp as _mcp
except Exception as _e:  # SDK mcp absent ou incompatible : l'API REST reste utilisable
    print(f"[Locus] Serveur MCP désactivé : {_e}")
    _mcp = None

FRONT = ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_settings().ensure_dirs()
    init_db()
    with session_scope() as db:
        seed.seed_reference(db)
        if get_settings().seed_demo:
            seed.seed_demo(db)
    scheduler.start()
    async with AsyncExitStack() as stack:
        if _mcp is not None:
            await stack.enter_async_context(_mcp.session_manager.run())
        yield
    scheduler.stop()


app = FastAPI(title="Locus API", version="1.0.0", description="API locale de gestion locative.", lifespan=lifespan)
app.add_middleware(GuardMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"], allow_credentials=False)
app.include_router(api.router)
if _mcp is not None:
    app.mount("/mcp", _mcp.streamable_http_app())
if FRONT.exists():
    app.mount("/static", StaticFiles(directory=FRONT), name="static")

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)

    @app.get("/api.js", include_in_schema=False)
    def apijs():
        return FileResponse(FRONT / "api.js", media_type="application/javascript")

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(FRONT / "locus.html")


def run():
    import uvicorn
    s = get_settings()
    uvicorn.run("app.main:app", host=s.host, port=s.port, log_level="info")


if __name__ == "__main__":
    run()
