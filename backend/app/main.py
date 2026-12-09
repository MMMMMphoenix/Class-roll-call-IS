from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import academics, appeals_and_reports, attendance, auth, data_center
from app.core.config import get_settings
from app.services.ws_manager import ws_manager

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        description="高校智慧课堂动态二维码防代签考勤与无门槛教学数据管理后端 API（V2.0）",
        version="2.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/v1/health", tags=["系统健康"])
    def health():
        return {"status": "ok", "app": settings.APP_NAME, "version": "2.0.0"}

    app.include_router(auth.router, prefix="/api/v1")
    app.include_router(academics.router, prefix="/api/v1")
    app.include_router(attendance.router, prefix="/api/v1")
    app.include_router(appeals_and_reports.router, prefix="/api/v1")
    app.include_router(data_center.router, prefix="/api/v1")

    @app.websocket("/ws/sessions/{session_code}")
    async def session_live_ws(websocket: WebSocket, session_code: str):
        await ws_manager.connect(session_code, websocket)
        try:
            while True:
                # Keep connection alive (accepts client ping frames/messages)
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect(session_code, websocket)

    # Optional built-in SPA serving when frontend/dist exists (single-process zero-config mode)
    if (FRONTEND_DIST / "index.html").exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith(("api/", "ws/", "docs", "redoc", "openapi.json")):
                raise HTTPException(status_code=404, detail="Not Found")
            return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app


app = create_app()
