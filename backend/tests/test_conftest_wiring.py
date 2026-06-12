from app.core.config import get_settings

def test_settings_point_at_test_db():
    assert "localhost:5433" in get_settings().DATABASE_URL

def test_org_fixture_builds_chain(db, org):
    assert org["saket"].manager_id == org["siddhant"].id
    assert org["siddhant"].manager_id == org["satish"].id
    assert org["satish"].manager_id == org["priti"].id
    assert org["priti"].manager_id is None
