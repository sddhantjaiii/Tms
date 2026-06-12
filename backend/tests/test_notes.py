from tests.conftest import login

def mk(client, subject_id, **kw):
    return client.post("/api/notes", json={"subjectId": subject_id,
                                           "body": "wasted time today", **kw})

def test_manager_writes_and_reads_own_note(client, org):
    login(client, "siddhant")
    r = mk(client, str(org["shivam"].id))
    assert r.status_code == 200
    notes = client.get(f"/api/notes?subjectId={org['shivam'].id}").json()
    assert len(notes) == 1 and notes[0]["body"] == "wasted time today"
    assert notes[0]["authorName"] == "Siddhant"

def test_subject_can_never_read_notes_about_self(client, org):
    login(client, "siddhant")
    mk(client, str(org["shivam"].id))
    login(client, "shivam")
    assert client.get(f"/api/notes?subjectId={org['shivam'].id}").json() == []

def test_cannot_note_someone_you_dont_manage(client, org):
    login(client, "saket")  # leaf, manages no one
    assert mk(client, str(org["shivam"].id)).status_code == 403

def test_shared_note_visible_to_direct_manager_only(client, org):
    # siddhant notes shivam, shares up; satish (siddhant's manager) sees it; priti does not
    login(client, "siddhant")
    mk(client, str(org["shivam"].id), sharedWithManager=True, body="shared concern")
    login(client, "satish")
    seen = client.get(f"/api/notes?subjectId={org['shivam'].id}").json()
    assert any(n["body"] == "shared concern" for n in seen)
    login(client, "priti")  # satish's manager, NOT siddhant's — must not see it
    assert client.get(f"/api/notes?subjectId={org['shivam'].id}").json() == []

def test_unshared_note_invisible_to_manager(client, org):
    login(client, "siddhant")
    mk(client, str(org["shivam"].id), body="private only")
    login(client, "satish")
    assert client.get(f"/api/notes?subjectId={org['shivam'].id}").json() == []

def test_author_edits_and_deletes_own_note(client, org):
    login(client, "siddhant")
    nid = mk(client, str(org["shivam"].id)).json()["id"]
    assert client.patch(f"/api/notes/{nid}", json={"body": "edited", "sharedWithManager": True}).status_code == 200
    assert client.delete(f"/api/notes/{nid}").status_code == 200
    assert client.get(f"/api/notes?subjectId={org['shivam'].id}").json() == []

def test_non_author_cannot_edit_or_delete(client, org):
    login(client, "siddhant")
    nid = mk(client, str(org["shivam"].id)).json()["id"]
    login(client, "satish")  # can see if shared, but never edit/delete
    assert client.patch(f"/api/notes/{nid}", json={"body": "x"}).status_code == 403
    assert client.delete(f"/api/notes/{nid}").status_code == 403

def test_note_create_audit_has_no_body(client, org, db):
    from app.db.models import AuditLog
    from sqlalchemy import select
    login(client, "siddhant")
    mk(client, str(org["shivam"].id), body="SECRET NOTE BODY")
    rows = db.execute(select(AuditLog).where(AuditLog.action == "note.create")).scalars().all()
    assert rows
    assert all("SECRET NOTE BODY" not in str(r.detail or "") for r in rows)
