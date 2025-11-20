from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import api_router
from .core.config import settings
from .core.dependencies import get_progress_manager
from .nicegui import init_nicegui

app = FastAPI(
    title="AI Document Intelligence API",
    version="0.1.0",
    description="APIs for document ingestion, structural profiling, schema synthesis, and extraction.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)

if settings.enable_nicegui:
    init_nicegui(app, settings)

progress_manager = get_progress_manager()


@app.websocket("/ws/jobs/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str) -> None:
    await progress_manager.connect(websocket, job_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        progress_manager.disconnect(websocket, job_id)
