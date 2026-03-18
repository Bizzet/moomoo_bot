"""
FastAPI application: CORS, lifespan, router mounting.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.process_manager import ProcessManager
from api.routers import dashboard, levels, pipeline, settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create shared ProcessManager
    app.state.pm = ProcessManager()
    yield
    # Shutdown: stop all subprocesses
    app.state.pm.shutdown_all()


app = FastAPI(title="moomoo_bot", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(pipeline.router)
app.include_router(settings.router)
app.include_router(levels.router)
app.include_router(dashboard.router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}
