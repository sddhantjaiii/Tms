"""RBAC subtree visibility. STUB — full implementation in Task 9."""
def visible_user_ids(db, me):
    return [me.id]

def is_manager(db, me) -> bool:
    return bool(me.is_admin)
