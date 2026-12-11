import getpass
import sys
from sqlalchemy import select
from app.db import SessionLocal
from app.models import User, UserRole
from app.security import hash_password

def main():
    email = input("Admin email: ").strip().lower()
    full_name = input("Admin full name: ").strip()
    password = getpass.getpass("Admin password (minimum 12 characters): ")
    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        sys.exit(1)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)):
            print("A user with this email already exists.")
            sys.exit(1)
        db.add(User(email=email, full_name=full_name, password_hash=hash_password(password), role=UserRole.admin, is_active=True))
        db.commit()
    print("Admin account created.")

if __name__ == "__main__":
    main()
