from __future__ import annotations

from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse

from .models import ChatRequest, CounselingBookingRequest, MoodCheckinRequest
from .services import DefaultServices, ServiceProtocol, encode_sse_event


class ServiceContainer:
    def __init__(self, services: ServiceProtocol) -> None:
        self.services = services


def create_app(services: ServiceProtocol | None = None) -> FastAPI:
    app = FastAPI(title="Health Demo Backend", version="0.1.0")
    container = ServiceContainer(services or DefaultServices())
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def get_services() -> ServiceProtocol:
        return container.services

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True}

    @app.get("/api/guides")
    def list_guides(svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        return {"guides": svc.list_guides()}

    @app.get("/api/guides/{guide_id}")
    def get_guide(guide_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        guide = svc.get_guide(guide_id)
        if not guide:
            raise HTTPException(status_code=404, detail="guide not found")
        return {"guide": guide}

    @app.get("/api/guides/{guide_id}/node/{node_id}")
    def get_guide_node(guide_id: str, node_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        node = svc.get_guide_node(guide_id, node_id)
        if not node:
            raise HTTPException(status_code=404, detail="node not found")
        return {"node": node}

    @app.post("/admin/index/{guide_id}")
    def enqueue_index(guide_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        result = svc.enqueue_index(guide_id)
        if not result.get("ok"):
            raise HTTPException(status_code=500, detail=result)
        return result

    @app.get("/admin/documents")
    def list_documents_admin(svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        return {"items": svc.list_documents_admin()}

    @app.get("/admin/documents/{guide_id}/index-preview")
    def get_index_preview(guide_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        preview = svc.get_index_preview(guide_id)
        if preview is None:
            raise HTTPException(status_code=404, detail="document not found")
        return preview

    @app.post("/admin/documents/{guide_id}/reindex")
    def reindex_document(guide_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        result = svc.enqueue_index(guide_id)
        if not result.get("ok"):
            raise HTTPException(status_code=500, detail=result)
        return result

    @app.get("/admin/documents/{guide_id}/status")
    def get_document_status(guide_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        status = svc.get_index_status(guide_id)
        if status is None:
            raise HTTPException(status_code=404, detail="document not found")
        return status

    @app.get("/admin/documents/{guide_id}/pdf")
    def get_document_pdf(guide_id: str, svc: ServiceProtocol = Depends(get_services)) -> Response:
        data = svc.get_guide_pdf(guide_id)
        if data is None:
            raise HTTPException(status_code=404, detail="pdf not found")
        content, mime_type = data
        return Response(content=content, media_type=mime_type, headers={"Cache-Control": "no-store"})

    @app.post("/api/chat/stream")
    def stream_chat(payload: ChatRequest, svc: ServiceProtocol = Depends(get_services)) -> StreamingResponse:
        def generator():
            for event in svc.stream_chat(
                payload.session_id,
                payload.message,
                user_id=payload.user_id,
                selected_role=payload.selected_role,
                tool_result=payload.tool_result,
            ):
                yield encode_sse_event(event.get("type", "message"), event.get("data", {}))

        return StreamingResponse(generator(), media_type="text/event-stream")

    @app.get("/api/profile/{user_id}/overview")
    def get_profile_overview(user_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        return svc.get_profile_overview(user_id)

    @app.post("/api/profile/{user_id}/mood-checkins")
    def create_mood_checkin(
        user_id: str,
        payload: MoodCheckinRequest,
        svc: ServiceProtocol = Depends(get_services),
    ) -> dict[str, Any]:
        return svc.create_mood_checkin(user_id, payload.model_dump())

    @app.get("/api/counseling/bookings")
    def list_counseling_bookings(user_id: str, svc: ServiceProtocol = Depends(get_services)) -> dict[str, Any]:
        return {"items": svc.list_counseling_bookings(user_id)}

    @app.post("/api/counseling/bookings")
    def create_counseling_booking(
        payload: CounselingBookingRequest,
        svc: ServiceProtocol = Depends(get_services),
    ) -> dict[str, Any]:
        result = svc.create_counseling_booking(payload.model_dump())
        if not result.get("ok"):
            raise HTTPException(status_code=500, detail=result)
        return result

    @app.post("/api/reports/upload")
    async def upload_report(
        user_id: str = Form(...),
        title: str = Form(""),
        file: UploadFile = File(...),
        svc: ServiceProtocol = Depends(get_services),
    ) -> dict[str, Any]:
        content = await file.read()
        result = svc.upload_report(
            user_id=user_id,
            filename=title.strip() or (file.filename or "report"),
            content=content,
            content_type=file.content_type or "application/octet-stream",
        )
        if not result.get("ok"):
            raise HTTPException(status_code=500, detail=result)
        return result

    return app


app = create_app()
