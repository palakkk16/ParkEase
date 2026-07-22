from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import PaymentMethod, PaymentStatus, ReservationStatus
from app.models.reservation import Reservation


# Max stay is under 24 hours (see fee tiers in datetime_utils)
MAX_DURATION_HOURS = 23


class ReservationCreate(BaseModel):
    vehicle_id: int
    slot_id: int
    reservation_start: datetime
    duration_hours: int = Field(ge=1, le=MAX_DURATION_HOURS)


class QRCheckRequest(BaseModel):
    qr_token: str = Field(min_length=1)


class ReservationResponse(BaseModel):
    id: int
    user_id: int
    vehicle_id: int
    slot_id: int
    slot_number: str
    floor: int
    vehicle_number: str
    vehicle_type: str
    price_per_hour: Decimal
    reservation_start: datetime
    reservation_end: datetime
    qr_token: str
    status: ReservationStatus
    check_in_time: Optional[datetime]
    check_out_time: Optional[datetime]
    total_amount: Optional[Decimal]
    payment_status: PaymentStatus
    payment_method: Optional[PaymentMethod]
    created_at: datetime
    estimated_fee: Optional[Decimal] = None

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_reservation(cls, reservation: Reservation) -> "ReservationResponse":
        from app.utils.datetime_utils import estimate_fee_for_duration_hours, hours_between

        hours = hours_between(
            reservation.reservation_start, reservation.reservation_end
        )
        try:
            estimated = estimate_fee_for_duration_hours(hours)
        except Exception:
            estimated = None

        return cls(
            id=reservation.id,
            user_id=reservation.user_id,
            vehicle_id=reservation.vehicle_id,
            slot_id=reservation.slot_id,
            slot_number=reservation.slot.slot_number,
            floor=reservation.slot.floor,
            vehicle_number=reservation.vehicle.vehicle_number,
            vehicle_type=reservation.vehicle.vehicle_type.value,
            price_per_hour=reservation.slot.price_per_hour,
            reservation_start=reservation.reservation_start,
            reservation_end=reservation.reservation_end,
            qr_token=reservation.qr_token,
            status=reservation.status,
            check_in_time=reservation.check_in_time,
            check_out_time=reservation.check_out_time,
            total_amount=reservation.total_amount,
            payment_status=reservation.payment_status,
            payment_method=reservation.payment_method,
            created_at=reservation.created_at,
            estimated_fee=estimated,
        )


class PaymentRequest(BaseModel):
    payment_method: PaymentMethod = PaymentMethod.UPI


class RazorpayOrderResponse(BaseModel):
    key_id: str
    order_id: str
    amount: int
    currency: str
    reservation_id: int
    name: str
    description: str


class RazorpayVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class BillResponse(BaseModel):
    reservation_id: int
    status: ReservationStatus
    reservation_start: datetime
    reservation_end: datetime
    check_in_time: Optional[datetime]
    check_out_time: Optional[datetime]
    parking_hours: Optional[Decimal] = None
    base_amount: Optional[Decimal]
    overtime_amount: Optional[Decimal]
    total_amount: Optional[Decimal]
    payment_status: PaymentStatus
    payment_method: Optional[PaymentMethod]
    price_per_hour: Decimal
    fee_note: str = ""


class CheckoutBillResponse(BillResponse):
    qr_token: str
    slot_number: str
    floor: int
    vehicle_number: str
    payment_url: str
    upi_uri: Optional[str]
    upi_vpa: Optional[str]
    razorpay_enabled: bool = False


class DashboardStats(BaseModel):
    total_slots: int
    available_slots: int
    occupied_slots: int
    maintenance_slots: int
    active_reservations: int
    completed_reservations: int
    expired_reservations: int
    cancelled_reservations: int
    total_revenue: Decimal


class SlotOccupancyItem(BaseModel):
    slot_id: int
    slot_number: str
    floor: int
    slot_status: str
    display_status: str
    price_per_hour: Decimal
    held: bool = False
    hold_expires_at: Optional[datetime] = None
    reservation_id: Optional[int] = None
    booking_status: Optional[ReservationStatus] = None
    vehicle_number: Optional[str] = None
    vehicle_type: Optional[str] = None
    vehicle_model: Optional[str] = None
    driver_name: Optional[str] = None
    driver_email: Optional[str] = None
    reservation_start: Optional[datetime] = None
    reservation_end: Optional[datetime] = None
    check_in_time: Optional[datetime] = None
    check_out_time: Optional[datetime] = None
    payment_status: Optional[PaymentStatus] = None
    total_amount: Optional[Decimal] = None
