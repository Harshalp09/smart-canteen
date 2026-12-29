from getpass import getpass
from sqlalchemy.orm import Session
from backend.database import Base,engine,SessionLocal
from backend import models
from backend.models import User
from backend.security import hash_password

def main():
    Base.metadata.create_all(bind=engine)
    db:Session=SessionLocal()
    try:
        name=input("Admin full name: ").strip(); email=input("Admin email: ").strip().lower()
        password=getpass("Admin password (minimum 12 characters): "); confirm=getpass("Confirm password: ")
        if len(password)<12: raise SystemExit("Password must contain at least 12 characters")
        if password!=confirm: raise SystemExit("Passwords do not match")
        existing=db.query(User).filter(User.email==email).first()
        if existing:
            if existing.role!="admin": raise SystemExit("This email already belongs to a non-admin account")
            raise SystemExit("Admin already exists for this email")
        db.add(User(name=name,email=email,password_hash=hash_password(password),role="admin",is_active=True)); db.commit()
        print("Administrator created successfully.")
    finally: db.close()
if __name__=="__main__": main()
