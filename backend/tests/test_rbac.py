from app.core import rbac

def test_saket_sees_only_himself(db, org):
    ids = rbac.visible_user_ids(db, org["saket"])
    assert ids == [org["saket"].id]

def test_siddhant_sees_his_subtree(db, org):
    ids = set(rbac.visible_user_ids(db, org["siddhant"]))
    assert ids == {org[n].id for n in ["siddhant", "shivam", "saket", "paras"]}

def test_priti_sees_everyone(db, org):
    assert len(rbac.visible_user_ids(db, org["priti"])) == 6

def test_admin_sees_everyone_regardless_of_chain(db, org):
    org["saket"].is_admin = True
    db.flush()
    assert len(rbac.visible_user_ids(db, org["saket"])) == 6

def test_can_manage_excludes_self_and_upward(db, org):
    assert rbac.can_manage(db, org["siddhant"], org["saket"].id)
    assert not rbac.can_manage(db, org["siddhant"], org["siddhant"].id)
    assert not rbac.can_manage(db, org["saket"], org["siddhant"].id)
    assert not rbac.can_manage(db, org["saket"], org["shivam"].id)  # sideways

def test_can_view_includes_self(db, org):
    assert rbac.can_view(db, org["saket"], org["saket"].id)
    assert not rbac.can_view(db, org["saket"], org["siddhant"].id)
    assert rbac.can_view(db, org["satish"], org["saket"].id)  # transitive down

def test_is_manager(db, org):
    assert rbac.is_manager(db, org["siddhant"])
    assert not rbac.is_manager(db, org["saket"])
