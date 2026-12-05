from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import User, Project, ProjectMember
from app.utils.security import current_user

router = APIRouter(prefix="/projects", tags=["Projects"])

@router.get("")
def my_projects(db: Session = Depends(get_db), user: User = Depends(current_user)):
    if user.role == "ADMIN":
        return db.query(Project).order_by(Project.created_at.desc()).all()
    ids = db.query(ProjectMember.project_id).filter(ProjectMember.user_id == user.id).all()
    return db.query(Project).filter(Project.id.in_([x[0] for x in ids])).all()
