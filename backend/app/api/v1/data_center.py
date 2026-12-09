from __future__ import annotations

import datetime as dt
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.base import get_db
from app.models import AuditLog, User
from app.services.data_center import (
    ENTITY_META,
    commit_excel_import,
    export_logical_backup_json,
    export_readable_excel_bundle,
    generate_excel_template,
    list_recycle_bin,
    preview_excel_import,
    restore_record,
)

router = APIRouter(prefix="/data-center", tags=["无门槛数据中心与审计运维"])


@router.get("/entities")
def list_supported_import_entities(_: User = Depends(require_roles("admin", "teacher"))):
    return [
        {"entity_type": k, "label": v["label"], "headers": v["headers"]}
        for k, v in ENTITY_META.items()
    ]


@router.get("/templates/{entity_type}")
def download_excel_template(
    entity_type: str,
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    try:
        data = generate_excel_template(db, entity_type)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    label = ENTITY_META[entity_type]["label"]
    fname = quote(f"{label}_导入模板.xlsx")
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"},
    )


@router.post("/import/{entity_type}/preview")
async def preview_import_excel(
    entity_type: str,
    file: UploadFile = File(...),
    _: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    try:
        return preview_excel_import(db, entity_type, raw)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"解析 Excel 失败：{exc}")


@router.post("/import/{entity_type}/commit")
async def commit_import_excel(
    entity_type: str,
    skip_errors: bool = Query(default=False),
    file: UploadFile = File(...),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    try:
        return commit_excel_import(
            db,
            entity_type,
            raw,
            operator_id=user.id,
            operator_role=user.role,
            skip_errors=skip_errors,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/recycle-bin")
def get_recycle_bin(
    table_key: str | None = Query(default=None),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return {"items": list_recycle_bin(db, table_key)}


class RestoreRequest(BaseModel):
    table: str
    id: int


@router.post("/recycle-bin/restore")
def restore_from_recycle_bin(
    req: RestoreRequest,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    try:
        return restore_record(db, req.table, req.id, operator_id=user.id, operator_role=user.role)
    except (ValueError, LookupError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/backup/json")
def download_backup_json(
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    data = export_logical_backup_json(db, operator_id=user.id, operator_role=user.role)
    fname = quote(f"智慧考勤系统_整库快照_{dt.datetime.now().strftime('%Y%m%d_%H%M')}.json")
    return Response(
        content=data,
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"},
    )


@router.get("/backup/excel")
def download_backup_excel(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    data = export_readable_excel_bundle(db)
    fname = quote(f"智慧考勤系统_中文总账簿_{dt.date.today().isoformat()}.xlsx")
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{fname}"},
    )


@router.get("/audit-logs")
def list_audit_logs(
    module: str | None = Query(default=None),
    limit: int = Query(default=80, ge=1, le=300),
    user: User = Depends(require_roles("admin", "teacher")),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    if module:
        stmt = stmt.where(AuditLog.module == module)
    if user.role == "teacher":
        stmt = stmt.where(AuditLog.operator_id == user.id)
    rows = db.scalars(stmt).all()
    user_map = {u.id: u.display_name for u in db.scalars(select(User)).all()}
    return [
        {
            "id": log.id,
            "operator_name": user_map.get(log.operator_id, "系统") if log.operator_id else "系统",
            "operator_role": log.operator_role or "system",
            "module": log.module,
            "action": log.action,
            "target_table": log.target_table,
            "target_id": log.target_id,
            "summary": log.summary,
            "client_ip": log.client_ip,
            "created_at": log.created_at.isoformat(),
        }
        for log in rows
    ]
