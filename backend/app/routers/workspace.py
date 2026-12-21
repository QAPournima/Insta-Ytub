from uuid import uuid4

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_operator
from app.bootstrap import ensure_default_workspace
from app.db import get_db
from app.errors import api_error
from app.models import User, WorkspaceInvite, WorkspaceMembership

router = APIRouter(dependencies=[Depends(require_operator)])


class InviteRequest(BaseModel):
    email: str


@router.get("/workspace")
def get_workspace(db: Session = Depends(get_db)):
    workspace = ensure_default_workspace(db)
    memberships = db.scalars(
        select(WorkspaceMembership).where(WorkspaceMembership.workspace_id == workspace.id)
    ).all()
    members = []
    for membership in memberships:
        user = db.get(User, membership.user_id)
        if user:
            members.append(
                {
                    "id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "role": membership.role,
                }
            )
    invites = db.scalars(select(WorkspaceInvite).where(WorkspaceInvite.workspace_id == workspace.id)).all()
    return {
        "id": str(workspace.id),
        "name": workspace.name,
        "members": members,
        "invites": [
            {"id": str(invite.id), "email": invite.email, "status": invite.status} for invite in invites
        ],
    }


@router.post("/workspace/invites")
def invite_teammate(payload: InviteRequest, db: Session = Depends(get_db)):
    email = payload.email.strip()
    if not email:
        raise api_error(422, "validation_error", "Email is required.")
    workspace = ensure_default_workspace(db)
    invite = WorkspaceInvite(id=uuid4(), workspace_id=workspace.id, email=email, status="pending")
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return {
        "id": str(invite.id),
        "email": invite.email,
        "status": invite.status,
        "email_sent": False,
        "message": "Invite recorded. No email was sent because outbound mail is not configured.",
    }
