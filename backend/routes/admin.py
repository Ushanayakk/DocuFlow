from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import User, Project, ProjectMember, ActivityLog
from app.schemas.schemas import ProjectIn, MemberIn
from app.utils.security import admin_user, hash_password

router = APIRouter(prefix="/admin", tags=["Admin"])

@router.get("/users")
def list_users(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    return db.query(User).order_by(User.created_at.desc()).all()

@router.post("/users/{user_id}/approve")
def approve_user(user_id: int, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    user = db.get(User, user_id)
    if not user: raise HTTPException(404, "User not found")
    user.account_status, user.approved_by, user.approved_at = "APPROVED", admin.id, datetime.utcnow()
    db.commit()
    return {"message": "User approved"}

@router.post("/users/{user_id}/reject")
def reject_user(user_id: int, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    user = db.get(User, user_id)
    if not user: raise HTTPException(404, "User not found")
    user.account_status = "REJECTED"
    db.commit()
    return {"message": "User rejected"}

@router.post("/projects", status_code=201)
def create_project(data: ProjectIn, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    if db.query(Project).filter(Project.project_code == data.project_code).first():
        raise HTTPException(409, "Project code already exists")
    p = Project(**data.model_dump(), created_by=admin.id)
    db.add(p); db.commit(); db.refresh(p)
    return p

@router.get("/projects")
def projects(db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    return db.query(Project).order_by(Project.created_at.desc()).all()

@router.post("/projects/{project_id}/members")
def add_member(project_id: int, data: MemberIn, db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    if not db.get(Project, project_id): raise HTTPException(404, "Project not found")
    user = db.get(User, data.user_id)
    if not user or user.account_status != "APPROVED": raise HTTPException(404, "Approved user not found")
    member = db.query(ProjectMember).filter_by(project_id=project_id, user_id=data.user_id).first()
    if member:
        member.can_upload = data.can_upload
    else:
        member = ProjectMember(project_id=project_id, user_id=data.user_id, added_by=admin.id, can_upload=data.can_upload)
        db.add(member)
    db.commit()
    return {"message": "Project member saved"}
