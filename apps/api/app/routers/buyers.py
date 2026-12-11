from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db import get_db
from app.dependencies import require_roles
from app.models import Buyer, User, UserRole
from app.schemas import BuyerCreate, BuyerResponse
from app.security import hash_password

router = APIRouter(prefix="/buyers", tags=["buyers"])

@router.post("", response_model=BuyerResponse, status_code=status.HTTP_201_CREATED)
def create_buyer(payload: BuyerCreate, db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.admin))):
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)) or db.scalar(select(Buyer).where(Buyer.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=email, full_name=payload.contact_name, password_hash=hash_password(payload.password), role=UserRole.buyer, is_active=True)
    db.add(user)
    db.flush()
    buyer = Buyer(user_id=user.id, business_name=payload.business_name, contact_name=payload.contact_name, email=email, phone=payload.phone)
    db.add(buyer)
    db.commit()
    db.refresh(buyer)
    return buyer

@router.get("/me", response_model=BuyerResponse)
def my_buyer_profile(db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.buyer))):
    buyer = db.scalar(select(Buyer).where(Buyer.user_id == user.id))
    if buyer is None:
        raise HTTPException(status_code=404, detail="Buyer profile not found")
    return buyer

@router.get("", response_model=list[BuyerResponse])
def list_buyers(db: Session = Depends(get_db), _: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff))):
    return list(db.scalars(select(Buyer).order_by(Buyer.business_name)).all())
