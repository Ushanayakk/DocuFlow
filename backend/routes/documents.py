import os, uuid
from pathlib import Path
from datetime import datetime
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.models import User, Project, ProjectMember, Document, DocumentVersion, DocumentPermission, ActivityLog, Notification
from app.utils.security import current_user, admin_user

router = APIRouter(prefix="/documents", tags=["Documents"])
UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED = {".docx", ".pdf", ".xlsx", ".txt"}

def can_access(db, user, doc_id, write=False):
    doc = db.get(Document, doc_id)
    if not doc: raise HTTPException(404, "Document not found")
    if user.role == "ADMIN": return doc
    perm = db.query(DocumentPermission).filter_by(document_id=doc_id, user_id=user.id, is_active=True).first()
    if not perm or (write and perm.permission_type != "WRITE"):
        raise HTTPException(403, "You do not have permission")
    return doc

@router.post("/upload", status_code=201)
async def upload_document(
    project_id: int = Form(...), title: str = Form(...), document_type: str = Form("OTHER"),
    document_status: str = Form("DRAFT"), file: UploadFile = File(...),
    db: Session = Depends(get_db), user: User = Depends(current_user)
):
    project = db.get(Project, project_id)
    if not project: raise HTTPException(404, "Project not found")
    member = db.query(ProjectMember).filter_by(project_id=project_id, user_id=user.id).first()
    if user.role != "ADMIN" and (not member or not member.can_upload):
        raise HTTPException(403, "You cannot upload to this project")
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED: raise HTTPException(400, "Only DOCX, PDF, XLSX and TXT files are allowed")
    safe_name = f"{uuid.uuid4().hex}{ext}"
    target = UPLOAD_DIR / safe_name
    data = await file.read()
    if len(data) > 25 * 1024 * 1024: raise HTTPException(413, "Maximum file size is 25 MB")
    target.write_bytes(data)
    doc = Document(project_id=project_id, document_type=document_type, document_title=title, created_by=user.id)
    db.add(doc); db.flush()
    version = DocumentVersion(document_id=doc.id, version_number=1, document_status=document_status,
        file_format=ext.lstrip("."), file_path=str(target), original_filename=file.filename or safe_name, uploaded_by=user.id)
    db.add(version)
    db.add(ActivityLog(user_id=user.id, document_id=doc.id, action="UPLOAD", details="Uploaded version 1"))
    db.commit()
    return {"message": "Document uploaded", "document_id": doc.id, "version": 1}

@router.get("")
def list_documents(project_id: int | None = None, db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(Document)
    if project_id: q = q.filter(Document.project_id == project_id)
    if user.role != "ADMIN":
        member_project_ids = [x[0] for x in db.query(ProjectMember.project_id).filter_by(user_id=user.id).all()]
        permitted_ids = [x[0] for x in db.query(DocumentPermission.document_id).filter_by(user_id=user.id, is_active=True).all()]
        q = q.filter(Document.project_id.in_(member_project_ids), Document.id.in_(permitted_ids))
    return q.order_by(Document.created_at.desc()).all()

@router.get("/{document_id}/versions")
def versions(document_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    can_access(db, user, document_id)
    return db.query(DocumentVersion).filter_by(document_id=document_id).order_by(DocumentVersion.version_number.desc()).all()

@router.get("/{document_id}/view")
def view_document(document_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    can_access(db, user, document_id)
    version = db.query(DocumentVersion).filter_by(document_id=document_id).order_by(DocumentVersion.version_number.desc()).first()
    if not version: raise HTTPException(404, "No file version found")
    if version.file_format == "pdf":
        return FileResponse(version.file_path, media_type="application/pdf", filename=version.original_filename, content_disposition_type="inline")
    if version.file_format == "txt":
        return FileResponse(version.file_path, media_type="text/plain", filename=version.original_filename)
    raise HTTPException(415, "In-app preview currently supports PDF and TXT. Download supported files if your permission allows.")

@router.get("/{document_id}/download")
def download_document(document_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = can_access(db, user, document_id)
    if user.role != "ADMIN":
        perm = db.query(DocumentPermission).filter_by(document_id=document_id, user_id=user.id, is_active=True).first()
        if not perm or perm.permission_type != "WRITE": raise HTTPException(403, "READ permission does not allow downloading")
    version = db.query(DocumentVersion).filter_by(document_id=document_id).order_by(DocumentVersion.version_number.desc()).first()
    if not version: raise HTTPException(404, "File not found")
    return FileResponse(version.file_path, filename=version.original_filename)

@router.post("/{document_id}/revisions", status_code=201)
async def upload_revision(document_id: int, file: UploadFile = File(...), document_status: str = Form("DRAFT"),
                          db: Session = Depends(get_db), user: User = Depends(current_user)):
    doc = can_access(db, user, document_id, write=True)
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED: raise HTTPException(400, "Unsupported file type")
    previous = db.query(DocumentVersion).filter_by(document_id=document_id).order_by(DocumentVersion.version_number.desc()).first()
    number = (previous.version_number if previous else 0) + 1
    target = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    data = await file.read()
    if len(data) > 25 * 1024 * 1024: raise HTTPException(413, "Maximum file size is 25 MB")
    target.write_bytes(data)
    v = DocumentVersion(document_id=document_id, version_number=number, document_status=document_status,
        file_format=ext.lstrip("."), file_path=str(target), original_filename=file.filename or target.name,
        uploaded_by=user.id, based_on_version_id=previous.id if previous else None)
    db.add(v); db.add(ActivityLog(user_id=user.id, document_id=document_id, action="NEW_VERSION", details=f"Uploaded version {number}"))
    db.commit()
    return {"message": "New version saved", "version": number}

@router.put("/{document_id}/permissions")
def set_permission(document_id: int, user_id: int = Form(...), permission_type: str = Form(...),
                   db: Session = Depends(get_db), admin: User = Depends(admin_user)):
    if permission_type not in ("READ", "WRITE"): raise HTTPException(400, "Permission must be READ or WRITE")
    if not db.get(Document, document_id) or not db.get(User, user_id): raise HTTPException(404, "Document or user not found")
    p = db.query(DocumentPermission).filter_by(document_id=document_id, user_id=user_id).first()
    if p:
        p.permission_type, p.is_active, p.granted_by = permission_type, True, admin.id
    else:
        db.add(DocumentPermission(document_id=document_id, user_id=user_id, permission_type=permission_type, granted_by=admin.id, is_active=True))
    db.commit()
    return {"message": f"{permission_type} permission granted"}
