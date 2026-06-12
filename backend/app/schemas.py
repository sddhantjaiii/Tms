import uuid
from pydantic import BaseModel, ConfigDict


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class UserOut(APIModel):
    id: uuid.UUID
    name: str
    email: str
    image: str | None = None
    roleTitle: str
    managerId: uuid.UUID | None = None
    isAdmin: bool
    active: bool
    allocationPct: int
    projectId: uuid.UUID | None = None

    @classmethod
    def from_user(cls, u):
        return cls(id=u.id, name=u.name, email=u.email, image=u.image,
                   roleTitle=u.role_title, managerId=u.manager_id, isAdmin=u.is_admin,
                   active=u.active, allocationPct=u.allocation_pct, projectId=u.project_id)


class MeResponse(APIModel):
    user: UserOut
    isManager: bool
    pendingProposals: int
