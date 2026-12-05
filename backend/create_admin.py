from getpass import getpass
from app.database import Base, engine, SessionLocal
from app.models.models import User
from app.utils.security import hash_password

Base.metadata.create_all(bind=engine)
db = SessionLocal()
try:
    email = input("Admin email: ").strip().lower()
    name = input("Admin full name: ").strip()
    password = getpass("Admin password (minimum 8 characters): ")
    if len(password) < 8:
        raise SystemExit("Password must contain at least 8 characters")
    existing = db.query(User).filter_by(email=email).first()
    if existing:
        raise SystemExit("This email already exists. Do not create a duplicate admin.")
    admin = User(full_name=name, email=email, password_hash=hash_password(password), role="ADMIN", account_status="APPROVED")
    db.add(admin); db.commit()
    print("Admin account created successfully.")
finally:
    db.close()
