from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import (
    PaymentMethod,
    PaymentStatus,
    ReservationStatus,
    SlotStatus,
    VehicleType,
)
from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation
from app.models.user import User, UserRole
from app.models.vehicle import Vehicle
from app.schemas.reservation_schema import ReservationCreate
from app.utils.datetime_utils import (
    calculate_bill,
    check_in_deadline,
    fee_for_hours,
    hours_between,
    ranges_overlap,
    utcnow,
)
from app.utils.qr_utils import generate_qr_png, generate_qr_token


# Keep floor rules here to avoid circular import with parking_service
_FLOOR_1_TYPES = {VehicleType.BIKE}
_FLOOR_2_TYPES = {VehicleType.CAR, VehicleType.SUV, VehicleType.EV}
ACTIVE_STATUSES = [ReservationStatus.RESERVED, ReservationStatus.CHECKED_IN]


def expire_overdue_reservations(db: Session) -> int:
    now = utcnow()
    reserved = (
        db.query(Reservation)
        .filter(Reservation.status == ReservationStatus.RESERVED)
        .all()
    )
    count = 0
    for reservation in reserved:
        if now > check_in_deadline(reservation.reservation_start):
            reservation.status = ReservationStatus.EXPIRED
            count += 1
    if count:
        db.commit()
    return count


def _get_owned_vehicle(vehicle_id: int, user: User, db: Session) -> Vehicle:
    vehicle = (
        db.query(Vehicle)
        .filter(Vehicle.id == vehicle_id, Vehicle.user_id == user.id)
        .first()
    )
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )
    return vehicle


def create_reservation(
    payload: ReservationCreate,
    user: User,
    db: Session,
) -> Reservation:
    expire_overdue_reservations(db)

    vehicle = _get_owned_vehicle(payload.vehicle_id, user, db)
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == payload.slot_id).first()
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Parking slot not found",
        )

    if slot.status != SlotStatus.AVAILABLE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Slot is {slot.status.value}",
        )

    now = utcnow()
    if (
        slot.hold_user_id is not None
        and slot.hold_expires_at is not None
        and slot.hold_expires_at <= now
    ):
        slot.hold_user_id = None
        slot.hold_expires_at = None
    elif (
        slot.hold_user_id is not None
        and slot.hold_expires_at is not None
        and slot.hold_expires_at > now
        and slot.hold_user_id != user.id
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot is temporarily held by another user",
        )

    if slot.floor == 1 and vehicle.vehicle_type not in _FLOOR_1_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Floor 1 is for two-wheelers (bike) only",
        )
    if slot.floor == 2 and vehicle.vehicle_type not in _FLOOR_2_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Floor 2 is for four-wheelers (car, suv, ev) only",
        )
    if slot.floor not in (1, 2):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only floors 1 and 2 are supported",
        )

    start = payload.reservation_start
    if payload.duration_hours >= 24:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parking cannot exceed 24 hours",
        )
    end = start + timedelta(hours=payload.duration_hours)

    if end <= start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reservation window",
        )

    existing = (
        db.query(Reservation)
        .filter(
            Reservation.slot_id == slot.id,
            Reservation.status.in_(ACTIVE_STATUSES),
        )
        .all()
    )
    for reservation in existing:
        if ranges_overlap(
            start,
            end,
            reservation.reservation_start,
            reservation.reservation_end,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slot already reserved for overlapping time",
            )

    reservation = Reservation(
        user_id=user.id,
        vehicle_id=vehicle.id,
        slot_id=slot.id,
        reservation_start=start,
        reservation_end=end,
        qr_token=generate_qr_token(),
        status=ReservationStatus.RESERVED,
        payment_status=PaymentStatus.PENDING,
    )
    # Booking confirmed — drop soft hold
    slot.hold_user_id = None
    slot.hold_expires_at = None
    db.add(reservation)
    db.commit()
    db.refresh(reservation)
    return reservation


def get_reservation(reservation_id: int, db: Session) -> Reservation:
    reservation = (
        db.query(Reservation).filter(Reservation.id == reservation_id).first()
    )
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reservation not found",
        )
    return reservation


def assert_can_access(reservation: Reservation, user: User) -> None:
    if user.role == UserRole.ADMIN:
        return
    if reservation.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not allowed to access this reservation",
        )


def list_user_reservations(
    user: User,
    db: Session,
    status_filter: ReservationStatus | None = None,
) -> list[Reservation]:
    expire_overdue_reservations(db)
    query = db.query(Reservation).filter(Reservation.user_id == user.id)
    if status_filter is not None:
        query = query.filter(Reservation.status == status_filter)
    return query.order_by(Reservation.created_at.desc()).all()


def list_all_reservations(
    db: Session,
    status_filter: ReservationStatus | None = None,
) -> list[Reservation]:
    expire_overdue_reservations(db)
    query = db.query(Reservation)
    if status_filter is not None:
        query = query.filter(Reservation.status == status_filter)
    return query.order_by(Reservation.created_at.desc()).all()


def cancel_reservation(
    reservation_id: int,
    user: User,
    db: Session,
) -> Reservation:
    expire_overdue_reservations(db)
    reservation = get_reservation(reservation_id, db)
    assert_can_access(reservation, user)

    if reservation.status != ReservationStatus.RESERVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only reserved bookings can be cancelled",
        )

    reservation.status = ReservationStatus.CANCELLED
    db.commit()
    db.refresh(reservation)
    return reservation


def get_qr_image(reservation_id: int, user: User, db: Session) -> bytes:
    reservation = get_reservation(reservation_id, db)
    assert_can_access(reservation, user)
    if reservation.status in (
        ReservationStatus.CANCELLED,
        ReservationStatus.EXPIRED,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="QR code is no longer valid",
        )
    return generate_qr_png(reservation.qr_token)


def _get_by_token(qr_token: str, db: Session) -> Reservation:
    reservation = (
        db.query(Reservation).filter(Reservation.qr_token == qr_token).first()
    )
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid QR token",
        )
    return reservation


def check_in(qr_token: str, user: User, db: Session) -> Reservation:
    expire_overdue_reservations(db)
    reservation = _get_by_token(qr_token, db)
    assert_can_access(reservation, user)

    if reservation.status != ReservationStatus.RESERVED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot check in when status is {reservation.status.value}",
        )

    now = utcnow()
    start = reservation.reservation_start
    deadline = check_in_deadline(start)

    # Allow a 2-minute early window for clock skew between devices
    if now < (start - timedelta(minutes=2)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Check-in is not allowed before reservation start",
        )
    if now > deadline:
        reservation.status = ReservationStatus.EXPIRED
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Check-in window has expired",
        )

    slot = reservation.slot
    reservation.check_in_time = now
    reservation.status = ReservationStatus.CHECKED_IN
    slot.status = SlotStatus.OCCUPIED
    db.commit()
    db.refresh(reservation)
    return reservation


def check_out(qr_token: str, user: User, db: Session) -> Reservation:
    reservation = _get_by_token(qr_token, db)
    assert_can_access(reservation, user)

    if reservation.status != ReservationStatus.CHECKED_IN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot check out when status is {reservation.status.value}",
        )

    now = utcnow()
    slot = reservation.slot
    stay_start = reservation.check_in_time or reservation.reservation_start
    stay_hours = hours_between(stay_start, now)
    if stay_hours >= 24:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parking cannot exceed 24 hours — check out earlier next time",
        )

    base, overtime, total = calculate_bill(
        reservation.reservation_start,
        reservation.reservation_end,
        now,
        Decimal(slot.price_per_hour),
        check_in_time=reservation.check_in_time,
    )

    reservation.check_out_time = now
    reservation.total_amount = total
    reservation.status = ReservationStatus.COMPLETED
    reservation.payment_status = PaymentStatus.PENDING
    slot.status = SlotStatus.AVAILABLE

    db.commit()
    db.refresh(reservation)
    return reservation


def _fee_note(hours: Decimal | None) -> str:
    if hours is None:
        return "Under 5h ₹10 · 5–10h ₹20 · 10–24h ₹30"
    if hours < 5:
        return f"{hours}h parked · under 5h tier (₹10)"
    if hours < 10:
        return f"{hours}h parked · 5–10h tier (₹20)"
    return f"{hours}h parked · 10–24h tier (₹30)"


def _bill_dict(reservation: Reservation, db: Session | None = None) -> dict:
    slot = reservation.slot
    price = Decimal(slot.price_per_hour)

    base = overtime = total = None
    parking_hours = None

    if reservation.check_out_time is not None:
        stay_start = reservation.check_in_time or reservation.reservation_start
        parking_hours = hours_between(stay_start, reservation.check_out_time)
        base, overtime, total = calculate_bill(
            reservation.reservation_start,
            reservation.reservation_end,
            reservation.check_out_time,
            price,
            check_in_time=reservation.check_in_time,
        )
        if reservation.total_amount is None:
            reservation.total_amount = total
            if db is not None:
                db.commit()
    else:
        stay_start = reservation.check_in_time or reservation.reservation_start
        stay_end = utcnow() if reservation.check_in_time else reservation.reservation_end
        parking_hours = hours_between(stay_start, stay_end)
        try:
            base = fee_for_hours(parking_hours)
        except HTTPException:
            base = Decimal("30.00")
        overtime = Decimal("0.00")
        total = base

    return {
        "reservation_id": reservation.id,
        "status": reservation.status,
        "reservation_start": reservation.reservation_start,
        "reservation_end": reservation.reservation_end,
        "check_in_time": reservation.check_in_time,
        "check_out_time": reservation.check_out_time,
        "parking_hours": parking_hours,
        "base_amount": base,
        "overtime_amount": overtime or Decimal("0.00"),
        "total_amount": reservation.total_amount or total or base,
        "payment_status": reservation.payment_status,
        "payment_method": reservation.payment_method,
        "price_per_hour": price,
        "fee_note": _fee_note(parking_hours),
    }


def get_bill(reservation_id: int, user: User, db: Session) -> dict:
    reservation = get_reservation(reservation_id, db)
    assert_can_access(reservation, user)
    return _bill_dict(reservation, db)


def _payment_url(qr_token: str) -> str:
    from app.config import settings

    base = settings.PUBLIC_BASE_URL.rstrip("/")
    return f"{base}/app/#/pay?token={qr_token}"


def build_upi_uri(amount: Decimal, reservation_id: int) -> tuple[str | None, str | None]:
    from app.config import settings
    from urllib.parse import quote

    vpa = (settings.UPI_VPA or "").strip().lower()
    # Placeholder is not a real collect account
    if not vpa or vpa in {"parkease@upi", "yourupi@paytm", "example@upi", "yourname@ybl"}:
        return None, None

    # Keep @ unescaped — many UPI apps reject pa=user%40bank
    payee = quote((settings.UPI_PAYEE_NAME or "ParkEase").strip(), safe=" ")
    am = f"{Decimal(amount).quantize(Decimal('0.01')):.2f}"
    # Short note; long/special notes trigger bank rejects on some PSPs
    note = quote(f"ParkEase-{reservation_id}", safe="-")
    uri = (
        f"upi://pay?pa={quote(vpa, safe='@.')}"
        f"&pn={payee}"
        f"&am={am}"
        f"&cu=INR"
        f"&tn={note}"
    )
    return uri, vpa


def get_checkout_by_token(qr_token: str, db: Session) -> dict:
    expire_overdue_reservations(db)
    reservation = _get_by_token(qr_token, db)

    if reservation.status != ReservationStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment checkout is only available after check-out",
        )

    bill = _bill_dict(reservation, db)
    amount = Decimal(bill["total_amount"] or 0)
    upi_uri, upi_vpa = build_upi_uri(amount, reservation.id)

    return {
        **bill,
        "qr_token": reservation.qr_token,
        "slot_number": reservation.slot.slot_number,
        "floor": reservation.slot.floor,
        "vehicle_number": reservation.vehicle.vehicle_number,
        "payment_url": _payment_url(reservation.qr_token),
        "upi_uri": upi_uri,
        "upi_vpa": upi_vpa,
        "razorpay_enabled": False,
    }


def payment_page_qr_png(qr_token: str, db: Session) -> bytes:
    checkout = get_checkout_by_token(qr_token, db)
    return generate_qr_png(checkout["payment_url"])


def upi_qr_png(qr_token: str, db: Session) -> bytes:
    checkout = get_checkout_by_token(qr_token, db)
    if not checkout.get("upi_uri"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="UPI is not configured",
        )
    if checkout["payment_status"] == PaymentStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation is already paid",
        )
    return generate_qr_png(checkout["upi_uri"])


def mark_paid(
    reservation_id: int,
    payment_method: PaymentMethod,
    user: User,
    db: Session,
) -> Reservation:
    """Admin records that payment was received (UPI QR or cash)."""
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only gate staff can confirm payment",
        )
    reservation = get_reservation(reservation_id, db)
    method = payment_method or PaymentMethod.UPI
    if method == PaymentMethod.CARD:
        method = PaymentMethod.UPI
    return _apply_payment(reservation, method, db)


def mark_paid_by_token(
    qr_token: str,
    payment_method: PaymentMethod,
    user: User,
    db: Session,
) -> Reservation:
    """Gate staff only — confirms payment after verifying receipt."""
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only gate staff can confirm payment after verifying receipt",
        )
    expire_overdue_reservations(db)
    reservation = _get_by_token(qr_token, db)
    method = payment_method or PaymentMethod.UPI
    if method == PaymentMethod.CARD:
        method = PaymentMethod.UPI
    return _apply_payment(reservation, method, db)


def create_razorpay_order(qr_token: str, db: Session) -> dict:
    from app.services import payment_service

    checkout = get_checkout_by_token(qr_token, db)
    if checkout["payment_status"] == PaymentStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation is already paid",
        )
    return payment_service.create_order(
        amount=Decimal(checkout["total_amount"]),
        reservation_id=checkout["reservation_id"],
        qr_token=qr_token,
        slot_number=checkout["slot_number"],
    )


def verify_razorpay_payment(
    qr_token: str,
    order_id: str,
    payment_id: str,
    signature: str,
    db: Session,
) -> Reservation:
    from app.services import payment_service

    expire_overdue_reservations(db)
    reservation = _get_by_token(qr_token, db)

    if reservation.status != ReservationStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment is only allowed after check-out",
        )
    if reservation.payment_status == PaymentStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation is already paid",
        )

    payment_service.verify_payment_signature(order_id, payment_id, signature)
    order = payment_service.fetch_order(order_id)
    notes = order.get("notes") or {}
    if notes.get("qr_token") != qr_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment order does not match this booking",
        )

    expected_paise = payment_service.amount_to_paise(
        Decimal(reservation.total_amount or 0)
    )
    if int(order.get("amount", 0)) != expected_paise:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Paid amount does not match parking bill",
        )

    payment = payment_service.fetch_payment(payment_id)
    if payment.get("status") not in {"authorized", "captured"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment not successful (status: {payment.get('status')})",
        )

    method = str(payment.get("method") or "").lower()
    if method in {"upi", "wallet"}:
        pay_method = PaymentMethod.UPI
    elif method in {"card", "emi", "cardless_emi"}:
        pay_method = PaymentMethod.CARD
    else:
        pay_method = PaymentMethod.UPI

    return _apply_payment(reservation, pay_method, db)


def _apply_payment(
    reservation: Reservation,
    payment_method: PaymentMethod,
    db: Session,
) -> Reservation:
    if reservation.status != ReservationStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment is only allowed after check-out",
        )
    if reservation.payment_status == PaymentStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reservation is already paid",
        )

    reservation.payment_status = PaymentStatus.PAID
    reservation.payment_method = payment_method
    db.commit()
    db.refresh(reservation)
    return reservation
