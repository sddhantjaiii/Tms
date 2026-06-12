"""Phase 5 serializers for briefs, rollups and utilization.

This module owns ONLY the response serializers (Foundation). The compute
bodies live in the per-unit service files (util_svc / rollup_svc / brief_svc),
imported by routers + scheduler against the locked signatures defined there.
"""
from app.db.models import Brief, Rollup


def brief_out(b: Brief) -> dict:
    return {
        "id": str(b.id),
        "recipientId": str(b.recipient_id),
        "briefDate": b.brief_date.isoformat(),
        "kind": b.kind,
        "contentMd": b.content_md,
        "sourceRefs": b.source_refs,
        "generatedAt": b.generated_at.isoformat() if b.generated_at else None,
    }


def rollup_out(r: Rollup) -> dict:
    return {
        "id": str(r.id),
        "managerId": str(r.manager_id),
        "rollDate": r.roll_date.isoformat(),
        "kind": r.kind,
        "summaryMd": r.summary_md,
        "sourceStandupIds": r.source_standup_ids,
        "status": r.status,
        "approvedAt": r.approved_at.isoformat() if r.approved_at else None,
        "createdAt": r.created_at.isoformat() if r.created_at else None,
    }


def utilization_out(user_id, month, derived_pct, manual, manual_pct,
                    by_project, rationale) -> dict:
    return {
        "userId": str(user_id),
        "month": month.isoformat() if hasattr(month, "isoformat") else month,
        "derivedPct": derived_pct,
        "manual": manual,
        "manualPct": manual_pct,
        "byProject": [
            {
                "projectName": p["projectName"],
                "effortPct": p["effortPct"],
                "rationale": p.get("rationale"),
            }
            for p in (by_project or [])
        ],
        "rationale": rationale,
    }
