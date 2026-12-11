from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int

class UserResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class BuyerCreate(BaseModel):
    business_name: str = Field(min_length=2, max_length=200)
    contact_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=12, max_length=128)

class BuyerResponse(BaseModel):
    id: str
    business_name: str
    contact_name: str
    email: EmailStr
    phone: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ProductCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    is_custom: bool = False

class ProductResponse(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    description: str | None
    is_custom: bool
    is_active: bool
    model_config = ConfigDict(from_attributes=True)

class OrderItemCreate(BaseModel):
    product_id: str | None = None
    description: str = Field(min_length=2, max_length=250)
    colour: str | None = Field(default=None, max_length=80)
    leather_specification: str | None = Field(default=None, max_length=160)
    sole_specification: str | None = Field(default=None, max_length=160)
    quantity_pairs: int = Field(gt=0, le=100000)
    size_breakdown: dict[str, int] = Field(min_length=1)
    customization_notes: str | None = Field(default=None, max_length=3000)

class OrderCreate(BaseModel):
    requested_delivery_date: datetime | None = None
    notes: str | None = Field(default=None, max_length=3000)
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)

class OrderItemResponse(BaseModel):
    id: str
    product_id: str | None
    description: str
    colour: str | None
    leather_specification: str | None
    sole_specification: str | None
    quantity_pairs: int
    size_breakdown: dict[str, int]
    customization_notes: str | None

class OrderResponse(BaseModel):
    id: str
    order_number: str
    buyer_id: str
    status: str
    requested_delivery_date: datetime | None
    committed_delivery_date: datetime | None
    notes: str | None
    created_at: datetime
    items: list[OrderItemResponse]

class OrderReview(BaseModel):
    status: str = Field(pattern="^(approved|rejected|under_review)$")
    committed_delivery_date: datetime | None = None
    review_note: str | None = Field(default=None, max_length=2000)


class PairResponse(BaseModel):
    id: str
    pair_code: str
    size: str
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PairEventCreate(BaseModel):
    stage: str = Field(min_length=2, max_length=80)
    event_type: str = Field(default="stage_update", pattern="^(stage_update|quality_hold|quality_pass|rework|packed|dispatched)$")
    result: str | None = Field(default=None, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)

class PairEventResponse(BaseModel):
    id: str
    stage: str
    event_type: str
    result: str | None
    occurred_at: datetime
    model_config = ConfigDict(from_attributes=True)

class BatchCreate(BaseModel):
    stage: str = Field(min_length=2, max_length=80)
    event_type: str = Field(default="stage_update", pattern="^(stage_update|quality_hold|quality_pass|rework|packed|dispatched)$")
    pair_ids: list[str] = Field(min_length=1, max_length=1000)
    notes: str | None = Field(default=None, max_length=2000)

class BatchResponse(BaseModel):
    id: str
    batch_code: str
    stage: str
    status: str
    pair_count: int
    occurred_at: datetime

class BuyerPairResponse(BaseModel):
    pair_code: str
    size: str
    status: str
    events: list[PairEventResponse]


class MaterialCreate(BaseModel):
    sku: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=200)
    category: str = Field(pattern="^(leather|sole|adhesive|thread|accessory|packaging|other)$")
    unit: str = Field(min_length=1, max_length=20)
    leather_type: str | None = Field(default=None, max_length=100)
    colour: str | None = Field(default=None, max_length=80)
    grade: str | None = Field(default=None, max_length=40)
    reorder_level: float = Field(default=0, ge=0)


class MaterialResponse(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    unit: str
    leather_type: str | None
    colour: str | None
    grade: str | None
    reorder_level: float
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class SupplierCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    contact_name: str | None = Field(default=None, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=2000)


class SupplierResponse(BaseModel):
    id: str
    name: str
    contact_name: str | None
    email: EmailStr | None
    phone: str | None
    address: str | None
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class StockReceiptCreate(BaseModel):
    material_id: str
    quantity: float = Field(gt=0, le=100000000)
    unit_cost: float | None = Field(default=None, ge=0)
    supplier_id: str | None = None
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class MaterialReservationCreate(BaseModel):
    material_id: str
    order_id: str
    quantity: float = Field(gt=0, le=100000000)
    notes: str | None = Field(default=None, max_length=2000)


class MaterialIssueCreate(BaseModel):
    reservation_id: str
    quantity: float = Field(gt=0, le=100000000)
    reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class ReservationResponse(BaseModel):
    id: str
    material_id: str
    order_id: str
    quantity: float
    issued_quantity: float
    status: str
    notes: str | None
    model_config = ConfigDict(from_attributes=True)


class StockLevelResponse(BaseModel):
    material_id: str
    sku: str
    name: str
    category: str
    unit: str
    on_hand: float
    reserved: float
    available: float
    reorder_level: float
    low_stock: bool


class StockMovementResponse(BaseModel):
    id: str
    material_id: str
    movement_type: str
    quantity_delta: float
    unit_cost: float | None
    supplier_id: str | None
    order_id: str | None
    reference: str | None
    notes: str | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class RouteStageCreate(BaseModel):
    stage_code: str = Field(min_length=2, max_length=80)
    stage_name: str = Field(min_length=2, max_length=120)
    sequence: int = Field(ge=1, le=100)
    estimated_minutes_per_pair: float = Field(gt=0, le=10000)


class RouteStageResponse(BaseModel):
    id: str
    product_id: str
    stage_code: str
    stage_name: str
    sequence: int
    estimated_minutes_per_pair: float
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class BomCreate(BaseModel):
    material_id: str
    quantity_per_pair: float = Field(gt=0, le=1000000)
    wastage_percent: float = Field(default=0, ge=0, le=100)


class BomResponse(BaseModel):
    id: str
    product_id: str
    material_id: str
    quantity_per_pair: float
    wastage_percent: float
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class ProductRoutingResponse(BaseModel):
    product_id: str
    routing: list[RouteStageResponse]
    bill_of_materials: list[BomResponse]


class ProductionPlanCreate(BaseModel):
    planned_start_at: datetime
    planned_end_at: datetime
    notes: str | None = Field(default=None, max_length=2000)


class ProductionPlanResponse(BaseModel):
    id: str
    order_item_id: str
    planned_start_at: datetime
    planned_end_at: datetime
    estimated_labor_minutes: float
    status: str
    notes: str | None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class WorkstationCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    department: str = Field(min_length=2, max_length=80)
    parallel_capacity: int = Field(default=1, ge=1, le=50)


class WorkstationResponse(BaseModel):
    id: str
    code: str
    name: str
    department: str
    parallel_capacity: int
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class OperatorCreate(BaseModel):
    employee_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=160)
    skill_department: str = Field(min_length=2, max_length=80)


class OperatorResponse(BaseModel):
    id: str
    employee_code: str
    full_name: str
    skill_department: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class ShiftCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    weekday: int = Field(ge=0, le=6, description="Monday=0 through Sunday=6")
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class ShiftResponse(BaseModel):
    id: str
    name: str
    weekday: int
    start_time: str
    end_time: str
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class ScheduleCreate(BaseModel):
    production_plan_id: str
    workstation_id: str
    operator_id: str | None = None
    stage_code: str = Field(min_length=2, max_length=80)
    starts_at: datetime
    ends_at: datetime


class ScheduleResponse(BaseModel):
    id: str
    production_plan_id: str
    workstation_id: str
    operator_id: str | None
    stage_code: str
    starts_at: datetime
    ends_at: datetime
    status: str
    model_config = ConfigDict(from_attributes=True)


class QualityChecklistItemCreate(BaseModel):
    code: str = Field(min_length=2, max_length=60)
    label: str = Field(min_length=2, max_length=180)
    instructions: str | None = Field(default=None, max_length=1000)
    is_required: bool = True


class QualityChecklistItemResponse(BaseModel):
    id: str
    product_id: str
    code: str
    label: str
    instructions: str | None
    is_required: bool
    is_active: bool
    model_config = ConfigDict(from_attributes=True)


class InspectionCheckResultCreate(BaseModel):
    checklist_item_id: str
    result: str = Field(pattern="^(pass|fail|na)$")
    notes: str | None = Field(default=None, max_length=1000)


class InspectionDefectCreate(BaseModel):
    defect_code: str = Field(min_length=2, max_length=60)
    category: str = Field(pattern="^(stitching|leather|sole_bonding|sizing|finishing|hardware|packaging|other)$")
    description: str = Field(min_length=3, max_length=1500)
    severity: str = Field(pattern="^(minor|major|critical)$")


class QualityInspectionCreate(BaseModel):
    outcome: str = Field(pattern="^(pass|fail|hold)$")
    results: list[InspectionCheckResultCreate] = Field(default_factory=list, max_length=100)
    defects: list[InspectionDefectCreate] = Field(default_factory=list, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)


class InspectionResultResponse(BaseModel):
    id: str
    checklist_item_id: str
    result: str
    notes: str | None
    model_config = ConfigDict(from_attributes=True)


class PairDefectResponse(BaseModel):
    id: str
    pair_id: str
    inspection_id: str
    defect_code: str
    category: str
    description: str
    severity: str
    status: str
    resolution_notes: str | None
    created_at: datetime
    resolved_at: datetime | None
    model_config = ConfigDict(from_attributes=True)


class QualityInspectionResponse(BaseModel):
    id: str
    pair_id: str
    outcome: str
    notes: str | None
    inspected_at: datetime
    results: list[InspectionResultResponse] = []
    defects: list[PairDefectResponse] = []


class DefectResolve(BaseModel):
    resolution_notes: str = Field(min_length=3, max_length=1500)


class QualityMetricsResponse(BaseModel):
    total_inspections: int
    inspected_pairs: int
    defect_count: int
    open_defects: int
    first_pass_yield_percent: float


class ShipmentCreate(BaseModel):
    pair_codes: list[str] = Field(min_length=1, max_length=1000)
    carrier: str = Field(min_length=2, max_length=120)
    tracking_number: str | None = Field(default=None, max_length=160)
    dispatch_reference: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)


class ShipmentEventCreate(BaseModel):
    event_code: str = Field(pattern="^(picked_up|in_transit|out_for_delivery|delivered|exception)$")
    description: str = Field(min_length=3, max_length=500)
    location: str | None = Field(default=None, max_length=180)
    occurred_at: datetime | None = None


class ShipmentPairResponse(BaseModel):
    pair_code: str
    size: str
    status: str


class ShipmentTrackingEventResponse(BaseModel):
    id: str
    event_code: str
    description: str
    location: str | None
    occurred_at: datetime
    model_config = ConfigDict(from_attributes=True)


class ShipmentResponse(BaseModel):
    id: str
    shipment_number: str
    order_id: str
    order_number: str
    carrier: str
    tracking_number: str | None
    dispatch_reference: str | None
    status: str
    notes: str | None
    dispatched_at: datetime
    delivered_at: datetime | None
    pairs: list[ShipmentPairResponse]
    events: list[ShipmentTrackingEventResponse]


class SupplierQuotationLineCreate(BaseModel):
    material_id: str
    unit_price: float = Field(ge=0, le=100000000)
    minimum_order_quantity: float = Field(default=0, ge=0, le=100000000)
    lead_time_days: int | None = Field(default=None, ge=0, le=3650)
    notes: str | None = Field(default=None, max_length=1000)


class SupplierQuotationCreate(BaseModel):
    supplier_id: str
    quotation_number: str = Field(min_length=2, max_length=40)
    valid_until: datetime | None = None
    lead_time_days: int | None = Field(default=None, ge=0, le=3650)
    payment_terms: str | None = Field(default=None, max_length=240)
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[SupplierQuotationLineCreate] = Field(min_length=1, max_length=200)


class SupplierQuotationLineResponse(BaseModel):
    id: str
    material_id: str
    unit_price: float
    minimum_order_quantity: float
    lead_time_days: int | None
    notes: str | None
    model_config = ConfigDict(from_attributes=True)


class SupplierQuotationResponse(BaseModel):
    id: str
    quotation_number: str
    supplier_id: str
    valid_until: datetime | None
    lead_time_days: int | None
    payment_terms: str | None
    notes: str | None
    status: str
    created_at: datetime
    lines: list[SupplierQuotationLineResponse]


class PurchaseOrderLineCreate(BaseModel):
    material_id: str
    ordered_quantity: float = Field(gt=0, le=100000000)
    unit_price: float = Field(ge=0, le=100000000)
    quotation_line_id: str | None = None
    notes: str | None = Field(default=None, max_length=1000)


class PurchaseOrderCreate(BaseModel):
    supplier_id: str
    quotation_id: str | None = None
    expected_delivery_at: datetime | None = None
    payment_terms: str | None = Field(default=None, max_length=240)
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[PurchaseOrderLineCreate] = Field(min_length=1, max_length=200)


class PurchaseOrderApproval(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    notes: str | None = Field(default=None, max_length=2000)


class PurchaseOrderLineResponse(BaseModel):
    id: str
    material_id: str
    ordered_quantity: float
    received_quantity: float
    unit_price: float
    notes: str | None
    model_config = ConfigDict(from_attributes=True)


class PurchaseOrderResponse(BaseModel):
    id: str
    po_number: str
    supplier_id: str
    quotation_id: str | None
    status: str
    expected_delivery_at: datetime | None
    payment_terms: str | None
    notes: str | None
    approved_at: datetime | None
    created_at: datetime
    lines: list[PurchaseOrderLineResponse]


class GoodsReceiptLineCreate(BaseModel):
    purchase_order_line_id: str
    received_quantity: float = Field(gt=0, le=100000000)
    accepted_quantity: float = Field(ge=0, le=100000000)
    notes: str | None = Field(default=None, max_length=1000)


class GoodsReceiptCreate(BaseModel):
    supplier_delivery_note: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=2000)
    lines: list[GoodsReceiptLineCreate] = Field(min_length=1, max_length=200)


class GoodsReceiptLineResponse(BaseModel):
    id: str
    purchase_order_line_id: str
    received_quantity: float
    accepted_quantity: float
    rejected_quantity: float
    unit_price: float
    model_config = ConfigDict(from_attributes=True)


class GoodsReceiptResponse(BaseModel):
    id: str
    grn_number: str
    purchase_order_id: str
    supplier_delivery_note: str | None
    received_at: datetime
    notes: str | None
    lines: list[GoodsReceiptLineResponse]


class SupplierPerformanceResponse(BaseModel):
    supplier_id: str
    supplier_name: str
    purchase_orders: int
    ordered_value: float
    received_quantity: float
    rejected_quantity: float
    rejection_rate_percent: float


class CostingAssumptionUpdate(BaseModel):
    currency: str = Field(default="INR", min_length=3, max_length=3, pattern="^[A-Z]{3}$")
    labour_rate_per_hour: float = Field(ge=0, le=100000000)
    overhead_per_pair: float = Field(ge=0, le=100000000)


class CostingAssumptionResponse(BaseModel):
    currency: str
    labour_rate_per_hour: float
    overhead_per_pair: float
    updated_at: datetime | None


class OrderSellingPriceUpdate(BaseModel):
    selling_price_per_pair: float = Field(ge=0, le=100000000)


class OrderCostEntryCreate(BaseModel):
    order_item_id: str | None = None
    cost_type: str = Field(pattern="^(direct_labor|overhead|other)$")
    description: str = Field(min_length=2, max_length=300)
    labour_minutes: float | None = Field(default=None, gt=0, le=10000000)
    hourly_rate: float | None = Field(default=None, ge=0, le=100000000)
    amount: float | None = Field(default=None, ge=0, le=1000000000)


class OrderCostEntryResponse(BaseModel):
    id: str
    order_id: str
    order_item_id: str | None
    cost_type: str
    description: str
    labour_minutes: float | None
    hourly_rate: float | None
    amount: float
    recorded_at: datetime
    model_config = ConfigDict(from_attributes=True)
