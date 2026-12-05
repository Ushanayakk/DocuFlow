from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.models.models import User
from app.schemas.schemas import RegisterIn, LoginIn, UserOut, TokenOut
from app.utils.security import hash_password, verify_password, create_token

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(409, "Email is already registered")
    user = User(full_name=data.full_name, email=data.email,
                password_hash=hash_password(data.password),
                role="USER", account_status="PENDING")
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email is already registered")
    return user

@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if user.account_status != "APPROVED":
        raise HTTPException(403, "Your account is waiting for admin approval")
    return TokenOut(access_token=create_token(user.id), role=user.role, full_name=user.full_name)
