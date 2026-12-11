from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies import require_roles
from app.models import (
    GoodsReceipt, GoodsReceiptLine, Material, PurchaseOrder, PurchaseOrderLine,
    StockMovement, Supplier, SupplierQuotation, SupplierQuotationLine,
    User, UserRole,
)
from app.schemas import (
    GoodsReceiptCreate, GoodsReceiptLineResponse, GoodsReceiptResponse,
    PurchaseOrderApproval, PurchaseOrderCreate, PurchaseOrderLineResponse,
    PurchaseOrderResponse, SupplierPerformanceResponse, SupplierQuotationCreate,
    SupplierQuotationLineResponse, SupplierQuotationResponse,
)

router = APIRouter(prefix="/procurement", tags=["procurement"])
FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)
ALL_FACTORY_ROLES = (UserRole.admin, UserRole.factory_staff)


def _supplier(db: Session, supplier_id: str) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if supplier is None or not supplier.is_active:
        raise HTTPException(status_code=404, detail="Active supplier not found")
    return supplier


def _quotation_response(db: Session, quote: SupplierQuotation) -> SupplierQuotationResponse:
    lines = db.scalars(select(SupplierQuotationLine).where(
        SupplierQuotationLine.quotation_id == quote.id
    ).order_by(SupplierQuotationLine.material_id)).all()
    return SupplierQuotationResponse(
        id=quote.id, quotation_number=quote.quotation_number, supplier_id=quote.supplier_id,
        valid_until=quote.valid_until, lead_time_days=quote.lead_time_days,
        payment_terms=quote.payment_terms, notes=quote.notes, status=quote.status,
        created_at=quote.created_at,
        lines=[SupplierQuotationLineResponse.model_validate(line) for line in lines],
    )


def _po_response(db: Session, po: PurchaseOrder) -> PurchaseOrderResponse:
    lines = db.scalars(select(PurchaseOrderLine).where(
        PurchaseOrderLine.purchase_order_id == po.id
    ).order_by(PurchaseOrderLine.id)).all()
    return PurchaseOrderResponse(
        id=po.id, po_number=po.po_number, supplier_id=po.supplier_id,
        quotation_id=po.quotation_id, status=po.status,
        expected_delivery_at=po.expected_delivery_at, payment_terms=po.payment_terms,
        notes=po.notes, approved_at=po.approved_at, created_at=po.created_at,
        lines=[PurchaseOrderLineResponse.model_validate(line) for line in lines],
    )


def _grn_response(db: Session, grn: GoodsReceipt) -> GoodsReceiptResponse:
    lines = db.scalars(select(GoodsReceiptLine).where(
        GoodsReceiptLine.goods_receipt_id == grn.id
    ).order_by(GoodsReceiptLine.id)).all()
    return GoodsReceiptResponse(
        id=grn.id, grn_number=grn.grn_number, purchase_order_id=grn.purchase_order_id,
        supplier_delivery_note=grn.supplier_delivery_note, received_at=grn.received_at,
        notes=grn.notes,
        lines=[GoodsReceiptLineResponse.model_validate(line) for line in lines],
    )


@router.post("/quotations", response_model=SupplierQuotationResponse, status_code=status.HTTP_201_CREATED)
def create_quotation(payload: SupplierQuotationCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    _supplier(db, payload.supplier_id)
    if len({line.material_id for line in payload.lines}) != len(payload.lines):
        raise HTTPException(status_code=422, detail="A quotation can contain each material only once")
    for line in payload.lines:
        material = db.get(Material, line.material_id)
        if material is None or not material.is_active:
            raise HTTPException(status_code=404, detail=f"Active material not found: {line.material_id}")
    quote = SupplierQuotation(
        quotation_number=payload.quotation_number.strip(), supplier_id=payload.supplier_id,
        valid_until=payload.valid_until, lead_time_days=payload.lead_time_days,
        payment_terms=payload.payment_terms, notes=payload.notes, created_by=user.id,
        lines=[SupplierQuotationLine(**line.model_dump()) for line in payload.lines],
    )
    db.add(quote)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Quotation number already exists or quotation could not be saved")
    db.refresh(quote)
    return _quotation_response(db, quote)


@router.get("/quotations", response_model=list[SupplierQuotationResponse])
def list_quotations(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    quotes = db.scalars(select(SupplierQuotation).order_by(SupplierQuotation.created_at.desc()).limit(300)).all()
    return [_quotation_response(db, quote) for quote in quotes]


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
def create_purchase_order(payload: PurchaseOrderCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    _supplier(db, payload.supplier_id)
    if len({line.material_id for line in payload.lines}) != len(payload.lines):
        raise HTTPException(status_code=422, detail="A purchase order can contain each material only once")
    quote = None
    quote_lines = {}
    if payload.quotation_id:
        quote = db.get(SupplierQuotation, payload.quotation_id)
        if quote is None or quote.supplier_id != payload.supplier_id or quote.status != "received":
            raise HTTPException(status_code=409, detail="Quotation must belong to the selected supplier and be available")
        if quote.valid_until and quote.valid_until.date() < datetime.now(timezone.utc).date():
            raise HTTPException(status_code=409, detail="Selected supplier quotation has expired")
        quote_lines = {
            line.id: line for line in db.scalars(select(SupplierQuotationLine).where(
                SupplierQuotationLine.quotation_id == quote.id
            )).all()
        }
    po_lines = []
    for line in payload.lines:
        material = db.get(Material, line.material_id)
        if material is None or not material.is_active:
            raise HTTPException(status_code=404, detail=f"Active material not found: {line.material_id}")
        if payload.quotation_id:
            quote_line = quote_lines.get(line.quotation_line_id or "")
            if quote_line is None or quote_line.material_id != line.material_id:
                raise HTTPException(status_code=422, detail="Every PO line must reference a matching line from the selected quotation")
            if Decimal(str(line.unit_price)) != Decimal(str(quote_line.unit_price)):
                raise HTTPException(status_code=422, detail="PO unit price must match the selected quotation line")
            if Decimal(str(line.ordered_quantity)) < Decimal(str(quote_line.minimum_order_quantity)):
                raise HTTPException(status_code=422, detail="Ordered quantity is below the supplier minimum order quantity")
        elif line.quotation_line_id:
            raise HTTPException(status_code=422, detail="Quotation line cannot be used without a quotation")
        po_lines.append(PurchaseOrderLine(
            material_id=line.material_id, quotation_line_id=line.quotation_line_id,
            ordered_quantity=Decimal(str(line.ordered_quantity)), unit_price=Decimal(str(line.unit_price)),
            notes=line.notes,
        ))
    po = PurchaseOrder(
        po_number=f"FFPO-{uuid4().hex[:10].upper()}", supplier_id=payload.supplier_id,
        quotation_id=payload.quotation_id, expected_delivery_at=payload.expected_delivery_at,
        payment_terms=payload.payment_terms or (quote.payment_terms if quote else None),
        notes=payload.notes, created_by=user.id, status="draft", lines=po_lines,
    )
    db.add(po)
    db.commit()
    db.refresh(po)
    return _po_response(db, po)


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    orders = db.scalars(select(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).limit(300)).all()
    return [_po_response(db, po) for po in orders]


@router.get("/purchase-orders/{po_id}", response_model=PurchaseOrderResponse)
def get_purchase_order(po_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    po = db.get(PurchaseOrder, po_id)
    if po is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    return _po_response(db, po)


@router.post("/purchase-orders/{po_id}/approval", response_model=PurchaseOrderResponse)
def review_purchase_order(po_id: str, payload: PurchaseOrderApproval, db: Session = Depends(get_db), user: User = Depends(require_roles(UserRole.admin))):
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update())
    if po is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status != "draft":
        raise HTTPException(status_code=409, detail="Only draft purchase orders can be approved or rejected")
    if payload.decision == "approve":
        po.status = "approved"
        po.approved_by = user.id
        po.approved_at = datetime.now(timezone.utc)
    else:
        po.status = "rejected"
    if payload.notes:
        po.notes = (po.notes + "\n" if po.notes else "") + f"Approval review: {payload.notes}"
    db.commit()
    db.refresh(po)
    return _po_response(db, po)


@router.post("/purchase-orders/{po_id}/receipts", response_model=GoodsReceiptResponse, status_code=status.HTTP_201_CREATED)
def receive_purchase_order(po_id: str, payload: GoodsReceiptCreate, db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update())
    if po is None:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    if po.status not in ("approved", "partially_received"):
        raise HTTPException(status_code=409, detail="Goods can only be received against an approved or partially received PO")
    line_ids = [line.purchase_order_line_id for line in payload.lines]
    if len(set(line_ids)) != len(line_ids):
        raise HTTPException(status_code=422, detail="Each purchase order line can appear only once per goods receipt")
    po_lines = db.scalars(select(PurchaseOrderLine).where(
        PurchaseOrderLine.purchase_order_id == po.id,
        PurchaseOrderLine.id.in_(line_ids),
    ).with_for_update()).all()
    by_id = {line.id: line for line in po_lines}
    if len(by_id) != len(line_ids):
        raise HTTPException(status_code=404, detail="One or more PO lines do not belong to this purchase order")
    receipt_lines = []
    movements = []
    for incoming in payload.lines:
        line = by_id[incoming.purchase_order_line_id]
        received = Decimal(str(incoming.received_quantity))
        accepted = Decimal(str(incoming.accepted_quantity))
        outstanding = Decimal(str(line.ordered_quantity)) - Decimal(str(line.received_quantity))
        if accepted > received:
            raise HTTPException(status_code=422, detail="Accepted quantity cannot exceed received quantity")
        if received > outstanding:
            raise HTTPException(status_code=409, detail="Receipt quantity exceeds outstanding PO quantity")
        rejected = received - accepted
        receipt_lines.append(GoodsReceiptLine(
            purchase_order_line_id=line.id, received_quantity=received,
            accepted_quantity=accepted, rejected_quantity=rejected,
            unit_price=line.unit_price, notes=incoming.notes,
        ))
        line.received_quantity = Decimal(str(line.received_quantity)) + received
        if accepted > 0:
            movements.append(StockMovement(
                material_id=line.material_id, movement_type="receipt",
                quantity_delta=accepted, unit_cost=line.unit_price,
                supplier_id=po.supplier_id,
                reference=None,
                notes=f"Goods receipt against {po.po_number}",
                created_by=user.id,
            ))
    grn = GoodsReceipt(
        grn_number=f"FFGRN-{uuid4().hex[:10].upper()}",
        purchase_order_id=po.id, supplier_delivery_note=payload.supplier_delivery_note,
        received_by=user.id, notes=payload.notes, lines=receipt_lines,
    )
    db.add(grn)
    db.add_all(movements)
    db.flush()
    db.refresh(grn)
    all_lines = db.scalars(select(PurchaseOrderLine).where(
        PurchaseOrderLine.purchase_order_id == po.id
    )).all()
    po.status = "received" if all(Decimal(str(line.received_quantity)) >= Decimal(str(line.ordered_quantity)) for line in all_lines) else "partially_received"
    db.commit()
    db.refresh(grn)
    return _grn_response(db, grn)


@router.get("/goods-receipts", response_model=list[GoodsReceiptResponse])
def list_goods_receipts(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    receipts = db.scalars(select(GoodsReceipt).order_by(GoodsReceipt.received_at.desc()).limit(300)).all()
    return [_grn_response(db, grn) for grn in receipts]


@router.get("/supplier-performance", response_model=list[SupplierPerformanceResponse])
def supplier_performance(db: Session = Depends(get_db), user: User = Depends(require_roles(*FACTORY_ROLES))):
    suppliers = db.scalars(select(Supplier).where(Supplier.is_active.is_(True)).order_by(Supplier.name)).all()
    result = []
    for supplier in suppliers:
        po_rows = db.scalars(select(PurchaseOrder).where(
            PurchaseOrder.supplier_id == supplier.id,
            PurchaseOrder.status.in_(("approved", "partially_received", "received")),
        )).all()
        ordered_value = Decimal("0")
        for po in po_rows:
            for line in db.scalars(select(PurchaseOrderLine).where(PurchaseOrderLine.purchase_order_id == po.id)).all():
                ordered_value += Decimal(str(line.ordered_quantity)) * Decimal(str(line.unit_price))
        received = db.scalar(select(func.coalesce(func.sum(GoodsReceiptLine.received_quantity), 0)).join(
            GoodsReceipt, GoodsReceiptLine.goods_receipt_id == GoodsReceipt.id
        ).join(PurchaseOrder, GoodsReceipt.purchase_order_id == PurchaseOrder.id).where(PurchaseOrder.supplier_id == supplier.id)) or 0
        rejected = db.scalar(select(func.coalesce(func.sum(GoodsReceiptLine.rejected_quantity), 0)).join(
            GoodsReceipt, GoodsReceiptLine.goods_receipt_id == GoodsReceipt.id
        ).join(PurchaseOrder, GoodsReceipt.purchase_order_id == PurchaseOrder.id).where(PurchaseOrder.supplier_id == supplier.id)) or 0
        received_d = Decimal(str(received))
        rejected_d = Decimal(str(rejected))
        result.append(SupplierPerformanceResponse(
            supplier_id=supplier.id, supplier_name=supplier.name, purchase_orders=len(po_rows),
            ordered_value=float(ordered_value), received_quantity=float(received_d),
            rejected_quantity=float(rejected_d),
            rejection_rate_percent=float((rejected_d / received_d * 100) if received_d else Decimal("0")),
        ))
    return result
