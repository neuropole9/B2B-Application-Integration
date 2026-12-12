from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import bindparam, select, text
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.session import get_db
from app.modules.users.models import User

router = APIRouter(tags=["Projects"])

STAGE_STATUS = {
    "customer_acquisition": "Quotation Preparation",
    "pending": "Quotation Pending",
    "in_progress": "Ongoing",
    "follow_up": "Request Catalog",
    "completed": "Completed",
}


@router.get("/api/projects")
def list_projects(
    clerk_user_id: CurrentUser,
    db: Session = Depends(get_db),
):
    user = db.execute(
        select(User).where(User.clerk_user_id == clerk_user_id)
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Project access is not enabled for this account",
        )
    if user.role not in {"admin", "super_admin"}:
        raise HTTPException(
            status_code=403,
            detail="Administrator permission required",
        )

    rows = db.execute(
        text(
            """
            SELECT p.id, p.name, p.location, p.project_manager_id,
                   manager.full_name AS project_manager_name,
                   p.stage, p.completion_percentage, p.created_by,
                   p.created_at, p.completed_at
            FROM projects AS p
            JOIN users AS manager ON manager.id = p.project_manager_id
            ORDER BY p.id DESC
            """
        )
    ).mappings().all()

    projects = []
    if rows:
        project_ids = [row["id"] for row in rows]
        member_rows = db.execute(
            text(
                """
                SELECT pm.project_id, u.id, u.full_name, u.role, u.is_active
                FROM project_members AS pm
                JOIN users AS u ON u.id = pm.user_id
                WHERE pm.project_id IN :project_ids
                ORDER BY u.full_name
                """
            ).bindparams(bindparam("project_ids", expanding=True)),
            {"project_ids": project_ids},
        ).mappings().all()
        members_by_project = {project_id: [] for project_id in project_ids}
        for member in member_rows:
            members_by_project[member["project_id"]].append(
                {
                    "id": member["id"],
                    "full_name": member["full_name"],
                    "role": member["role"],
                    "is_active": member["is_active"],
                }
            )

        for row in rows:
            project = dict(row)
            project["field_values"] = {
                "project_name": row["name"],
                "location": row["location"],
                "status": STAGE_STATUS.get(row["stage"], ""),
            }
            project["members"] = members_by_project[row["id"]]
            projects.append(project)

    return {"projects": projects, "total": len(projects)}
