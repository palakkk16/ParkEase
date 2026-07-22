from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.enums import PaymentStatus, ReservationStatus, SlotStatus
from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation
from app.schemas.reservation_schema import SlotOccupancyItem
from app.services.parking_service import expire_slot_holds, hold_is_active
from app.services.reservation_service import expire_overdue_reservations
from app.utils.datetime_utils import utcnow


def get_dashboard_stats(db: Session) -> dict:
    expire_overdue_reservations(db)

    total_slots = db.query(func.count(ParkingSlot.id)).scalar() or 0
    available_slots = (
        db.query(func.count(ParkingSlot.id))
        .filter(ParkingSlot.status == SlotStatus.AVAILABLE)
        .scalar()
        or 0
    )
    occupied_slots = (
        db.query(func.count(ParkingSlot.id))
        .filter(ParkingSlot.status == SlotStatus.OCCUPIED)
        .scalar()
        or 0
    )
    maintenance_slots = (
        db.query(func.count(ParkingSlot.id))
        .filter(ParkingSlot.status == SlotStatus.MAINTENANCE)
        .scalar()
        or 0
    )

    def count_status(*statuses: ReservationStatus) -> int:
        return (
            db.query(func.count(Reservation.id))
            .filter(Reservation.status.in_(statuses))
            .scalar()
            or 0
        )

    revenue = (
        db.query(func.coalesce(func.sum(Reservation.total_amount), 0))
        .filter(Reservation.payment_status == PaymentStatus.PAID)
        .scalar()
    )

    return {
        "total_slots": total_slots,
        "available_slots": available_slots,
        "occupied_slots": occupied_slots,
        "maintenance_slots": maintenance_slots,
        "active_reservations": count_status(
            ReservationStatus.RESERVED,
            ReservationStatus.CHECKED_IN,
        ),
        "completed_reservations": count_status(ReservationStatus.COMPLETED),
        "expired_reservations": count_status(ReservationStatus.EXPIRED),
        "cancelled_reservations": count_status(ReservationStatus.CANCELLED),
        "total_revenue": Decimal(str(revenue)).quantize(Decimal("0.01")),
    }


def get_live_occupancy(db: Session) -> list[SlotOccupancyItem]:
    """Per-bay live view for admin: plate, driver, check-in/out, booking window."""
    expire_overdue_reservations(db)
    expire_slot_holds(db)

    now = utcnow()
    slots = (
        db.query(ParkingSlot)
        .order_by(ParkingSlot.floor, ParkingSlot.slot_number)
        .all()
    )
    active = (
        db.query(Reservation)
        .options(
            joinedload(Reservation.vehicle),
            joinedload(Reservation.user),
            joinedload(Reservation.slot),
        )
        .filter(
            Reservation.status.in_(
                [ReservationStatus.RESERVED, ReservationStatus.CHECKED_IN]
            )
        )
        .all()
    )

    by_slot: dict[int, list[Reservation]] = {}
    for reservation in active:
        by_slot.setdefault(reservation.slot_id, []).append(reservation)

    def pick_booking(rows: list[Reservation]) -> Reservation | None:
        if not rows:
            return None
        checked_in = [r for r in rows if r.status == ReservationStatus.CHECKED_IN]
        if checked_in:
            return checked_in[0]
        upcoming = sorted(rows, key=lambda r: r.reservation_start)
        return upcoming[0]

    items: list[SlotOccupancyItem] = []
    for slot in slots:
        booking = pick_booking(by_slot.get(slot.id, []))
        held = hold_is_active(slot, now)

        if slot.status == SlotStatus.MAINTENANCE:
            display = "maintenance"
        elif slot.status == SlotStatus.OCCUPIED or (
            booking and booking.status == ReservationStatus.CHECKED_IN
        ):
            display = "occupied"
        elif booking and booking.status == ReservationStatus.RESERVED:
            display = "reserved"
        elif held:
            display = "held"
        else:
            display = "available"

        item = SlotOccupancyItem(
            slot_id=slot.id,
            slot_number=slot.slot_number,
            floor=slot.floor,
            slot_status=slot.status.value,
            display_status=display,
            price_per_hour=slot.price_per_hour,
            held=held,
            hold_expires_at=slot.hold_expires_at if held else None,
        )

        if booking:
            item.reservation_id = booking.id
            item.booking_status = booking.status
            item.vehicle_number = booking.vehicle.vehicle_number
            item.vehicle_type = booking.vehicle.vehicle_type.value
            item.vehicle_model = booking.vehicle.vehicle_model
            item.driver_name = booking.user.name
            item.driver_email = booking.user.email
            item.reservation_start = booking.reservation_start
            item.reservation_end = booking.reservation_end
            item.check_in_time = booking.check_in_time
            item.check_out_time = booking.check_out_time
            item.payment_status = booking.payment_status
            item.total_amount = booking.total_amount

        items.append(item)

    return items
