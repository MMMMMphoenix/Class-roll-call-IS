from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog


def write_audit_log(
    db: Session,
    *,
    module: str,
    action: str,
    target_table: str,
    summary: str,
    target_id: int | None = None,
    operator_id: int | None = None,
    operator_role: str | None = None,
    before_json: dict[str, Any] | None = None,
    after_json: dict[str, Any] | None = None,
    client_ip: str | None = None,
) -> AuditLog:
    log = AuditLog(
        operator_id=operator_id,
        operator_role=operator_role,
        module=module,
        action=action,
        target_table=target_table,
        target_id=target_id,
        summary=summary[:255],
        before_json=before_json,
        after_json=after_json,
        client_ip=client_ip,
    )
    db.add(log)
    return log
