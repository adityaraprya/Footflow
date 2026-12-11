from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_roles
from app.models import Product, User, UserRole
from app.schemas import ProductCreate, ProductResponse

router = APIRouter(prefix="/products", tags=["products"])

@router.get("", response_model=list[ProductResponse])
def list_products(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff, UserRole.buyer)),
):
    return list(db.scalars(select(Product).where(Product.is_active.is_(True)).order_by(Product.name)).all())

@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff)),
):
    sku = payload.sku.strip().upper()
    if db.scalar(select(Product).where(Product.sku == sku)):
        raise HTTPException(status_code=409, detail="SKU already exists")
    product = Product(
        sku=sku, name=payload.name.strip(), category=payload.category.strip(),
        description=payload.description, is_custom=payload.is_custom, is_active=True,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product

@router.put("/{product_id}", response_model=ProductResponse)
def update_product(
    product_id: str,
    payload: ProductCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin, UserRole.factory_staff)),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    sku = payload.sku.strip().upper()
    duplicate = db.scalar(select(Product).where(Product.sku == sku, Product.id != product_id))
    if duplicate:
        raise HTTPException(status_code=409, detail="SKU already exists")
    product.sku = sku
    product.name = payload.name.strip()
    product.category = payload.category.strip()
    product.description = payload.description
    product.is_custom = payload.is_custom
    db.commit()
    db.refresh(product)
    return product

@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_product(
    product_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin)),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    product.is_active = False
    db.commit()
