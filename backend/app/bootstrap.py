from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, Workspace, WorkspaceMembership


def ensure_default_workspace(db: Session) -> Workspace:
    workspace = db.scalars(select(Workspace)).first()
    if workspace:
        return workspace

    user = User(id=uuid4(), email="owner@local.studio", display_name="Owner")
    workspace = Workspace(id=uuid4(), name="My Studio")
    membership = WorkspaceMembership(
        id=uuid4(),
        workspace_id=workspace.id,
        user_id=user.id,
        role="owner",
    )
    db.add_all([user, workspace, membership])
    db.commit()
    db.refresh(workspace)
    return workspace
