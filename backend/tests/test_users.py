from tests.conftest import login


def test_users_list_is_subtree_scoped(client, org):
    login(client, "saket")
    names = {u["name"] for u in client.get("/api/users").json()}
    assert names == {"Saket"}


def test_siddhant_sees_team(client, org):
    login(client, "siddhant")
    names = {u["name"] for u in client.get("/api/users").json()}
    assert names == {"Siddhant", "Shivam", "Saket", "Paras"}


def test_user_detail_forbidden_outside_subtree(client, org):
    login(client, "saket")
    res = client.get(f"/api/users/{org['siddhant'].id}")
    assert res.status_code == 403


def test_user_detail_includes_canmanage(client, org):
    login(client, "siddhant")
    res = client.get(f"/api/users/{org['saket'].id}").json()
    assert res["canManage"] is True
    own = client.get(f"/api/users/{org['siddhant'].id}").json()
    assert own["canManage"] is False


def test_projects_listable_by_anyone(client, org, db):
    from app.db.models import Project
    db.add(Project(name="AI Platform Development")); db.flush()
    login(client, "saket")
    body = client.get("/api/projects").json()
    assert any(p["name"] == "AI Platform Development" for p in body)


def test_audit_service_writes_rows(db, org):
    from app.services.audit import log_audit
    from app.db.models import AuditLog
    from sqlalchemy import select
    log_audit(db, actor=org["siddhant"], action="x.test", entity="x", entity_id="1",
              detail={"k": "v"})
    row = db.execute(select(AuditLog).where(AuditLog.action == "x.test")).scalar_one()
    assert row.actor_name == "Siddhant" and row.detail == {"k": "v"} and row.via_ai is False
