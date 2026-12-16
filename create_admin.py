
import getpass

from sqlalchemy import func

from app.database import SessionLocal
from app.models import User
from app.core.security import hash_password


def create_admin():
    db = SessionLocal()

    try:
        email = input("Admin email: ").strip().lower()

        if not email:
            print("Email cannot be empty.")
            return

        existing_user = db.query(User).filter(
            func.lower(User.email) == email
        ).first()

        if existing_user:
            if existing_user.role == "admin":
                print("This admin account already exists.")
            else:
                print(
                    "An account with this email already exists "
                    "as a normal user. No changes made."
                )
            return

        password = getpass.getpass("Admin password: ")
        confirm_password = getpass.getpass("Confirm password: ")

        if password != confirm_password:
            print("Passwords do not match.")
            return

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        admin = User(
            email=email,
            hashed_password=hash_password(password),
            role="admin"
        )

        db.add(admin)
        db.commit()

        print(f"Admin account created successfully: {email}")

    except Exception as error:
        db.rollback()
        print(f"Error creating admin: {error}")

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
