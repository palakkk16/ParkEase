from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.models.enums import ReservationStatus, SlotStatus, VehicleType
from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.parking_slot_schema import (
    ParkingSlotCreate,
    ParkingSlotResponse,
    ParkingSlotUpdate,
)
from app.services.reservation_service import expire_overdue_reservations
from app.utils.datetime_utils import ranges_overlap, utcnow

FLOOR_1_TYPES = {VehicleType.BIKE}
FLOOR_2_TYPES = {VehicleType.CAR, VehicleType.SUV, VehicleType.EV}
ACTIVE_RESERVATION_STATUSES = [
    ReservationStatus.RESERVED,
    ReservationStatus.CHECKED_IN,
]


def _validate_floor_vehicle_type(floor: int, vehicle_type: VehicleType) -> None:
    if floor == 1 and vehicle_type not in FLOOR_1_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Floor 1 is for two-wheelers only (bike)",
        )
    if floor == 2 and vehicle_type not in FLOOR_2_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Floor 2 is for four-wheelers only (car, suv, ev)",
        )
    if floor not in (1, 2):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only floors 1 and 2 are supported",
        )


def expire_slot_holds(db: Session) -> int:
    now = utcnow()
    expired = (
        db.query(ParkingSlot)
        .filter(
            ParkingSlot.hold_expires_at.isnot(None),
            ParkingSlot.hold_expires_at <= now,
        )
        .all()
    )
    for slot in expired:
        slot.hold_user_id = None
        slot.hold_expires_at = None
    if expired:
        db.commit()
    return len(expired)


def clear_slot_hold(slot: ParkingSlot) -> None:
    slot.hold_user_id = None
    slot.hold_expires_at = None


def hold_is_active(slot: ParkingSlot, now: datetime | None = None) -> bool:
    now = now or utcnow()
    return (
        slot.hold_user_id is not None
        and slot.hold_expires_at is not None
        and slot.hold_expires_at > now
    )


def slot_has_overlap(
    db: Session,
    slot_id: int,
    start: datetime,
    end: datetime,
) -> bool:
    reservations = (
        db.query(Reservation)
        .filter(
            Reservation.slot_id == slot_id,
            Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
        )
        .all()
    )
    return any(
        ranges_overlap(
            start,
            end,
            reservation.reservation_start,
            reservation.reservation_end,
        )
        for reservation in reservations
    )


def to_slot_response(
    slot: ParkingSlot,
    db: Session,
    current_user: User | None = None,
    window_start: datetime | None = None,
    window_end: datetime | None = None,
) -> ParkingSlotResponse:
    now = utcnow()
    held_by_me = False
    display = "available"

    if slot.status == SlotStatus.MAINTENANCE:
        display = "maintenance"
    elif slot.status == SlotStatus.OCCUPIED:
        display = "occupied"
    elif hold_is_active(slot, now):
        if current_user and slot.hold_user_id == current_user.id:
            held_by_me = True
            display = "available"
        else:
            display = "occupied"
    elif (
        window_start is not None
        and window_end is not None
        and slot_has_overlap(db, slot.id, window_start, window_end)
    ):
        display = "occupied"

    return ParkingSlotResponse(
        id=slot.id,
        slot_number=slot.slot_number,
        floor=slot.floor,
        vehicle_type=slot.vehicle_type,
        price_per_hour=slot.price_per_hour,
        status=slot.status,
        display_status=display,
        held_by_me=held_by_me,
        hold_expires_at=slot.hold_expires_at if hold_is_active(slot, now) else None,
    )


def create_slot(payload: ParkingSlotCreate, db: Session) -> ParkingSlotResponse:
    existing = (
        db.query(ParkingSlot)
        .filter(ParkingSlot.slot_number == payload.slot_number)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot number already exists",
        )

    _validate_floor_vehicle_type(payload.floor, payload.vehicle_type)

    slot = ParkingSlot(**payload.model_dump())
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return to_slot_response(slot, db)


def list_slots(
    db: Session,
    current_user: User | None = None,
    floor: int | None = None,
    vehicle_type=None,
    status: SlotStatus | None = None,
    window_start: datetime | None = None,
    window_end: datetime | None = None,
) -> list[ParkingSlotResponse]:
    expire_overdue_reservations(db)
    expire_slot_holds(db)

    query = db.query(ParkingSlot)
    if floor is not None:
        query = query.filter(ParkingSlot.floor == floor)
    if vehicle_type is not None:
        query = query.filter(ParkingSlot.vehicle_type == vehicle_type)
    if status is not None:
        query = query.filter(ParkingSlot.status == status)
    slots = query.order_by(ParkingSlot.floor, ParkingSlot.slot_number).all()
    return [
        to_slot_response(slot, db, current_user, window_start, window_end)
        for slot in slots
    ]


def get_slot(
    slot_id: int,
    db: Session,
    current_user: User | None = None,
) -> ParkingSlotResponse:
    expire_slot_holds(db)
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Parking slot not found",
        )
    return to_slot_response(slot, db, current_user)


def _get_slot_orm(slot_id: int, db: Session) -> ParkingSlot:
    slot = db.query(ParkingSlot).filter(ParkingSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Parking slot not found",
        )
    return slot


def update_slot(
    slot_id: int,
    payload: ParkingSlotUpdate,
    db: Session,
) -> ParkingSlotResponse:
    slot = _get_slot_orm(slot_id, db)
    data = payload.model_dump(exclude_unset=True)

    if "slot_number" in data and data["slot_number"] is not None:
        conflict = (
            db.query(ParkingSlot)
            .filter(
                ParkingSlot.slot_number == data["slot_number"],
                ParkingSlot.id != slot.id,
            )
            .first()
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slot number already exists",
            )

    next_floor = data.get("floor", slot.floor)
    next_type = data.get("vehicle_type", slot.vehicle_type)
    _validate_floor_vehicle_type(next_floor, next_type)

    for key, value in data.items():
        setattr(slot, key, value)

    db.commit()
    db.refresh(slot)
    return to_slot_response(slot, db)


def set_maintenance(slot_id: int, enable: bool, db: Session) -> ParkingSlotResponse:
    slot = _get_slot_orm(slot_id, db)
    if enable:
        if slot.status == SlotStatus.OCCUPIED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot mark an occupied slot as maintenance",
            )
        slot.status = SlotStatus.MAINTENANCE
        clear_slot_hold(slot)
    else:
        if slot.status == SlotStatus.MAINTENANCE:
            slot.status = SlotStatus.AVAILABLE
    db.commit()
    db.refresh(slot)
    return to_slot_response(slot, db)


def delete_slot(slot_id: int, db: Session) -> None:
    slot = _get_slot_orm(slot_id, db)
    active = (
        db.query(Reservation)
        .filter(
            Reservation.slot_id == slot.id,
            Reservation.status.in_(ACTIVE_RESERVATION_STATUSES),
        )
        .first()
    )
    if active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete slot with active reservations",
        )
    db.delete(slot)
    db.commit()


def place_hold(slot_id: int, user: User, db: Session) -> ParkingSlotResponse:
    """Soft-lock a bay for ~1 minute while the user finishes booking."""
    expire_overdue_reservations(db)
    expire_slot_holds(db)

    slot = _get_slot_orm(slot_id, db)

    if slot.status == SlotStatus.MAINTENANCE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Slot is under maintenance",
        )
    if slot.status == SlotStatus.OCCUPIED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot is occupied",
        )
    if hold_is_active(slot) and slot.hold_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Slot is temporarily held by another user",
        )

    # One active hold per user — release previous bays
    previous = (
        db.query(ParkingSlot)
        .filter(
            ParkingSlot.hold_user_id == user.id,
            ParkingSlot.id != slot.id,
        )
        .all()
    )
    for other in previous:
        clear_slot_hold(other)

    slot.hold_user_id = user.id
    slot.hold_expires_at = utcnow() + timedelta(seconds=settings.SLOT_HOLD_SECONDS)
    db.commit()
    db.refresh(slot)
    return to_slot_response(slot, db, user)


def release_hold(slot_id: int, user: User, db: Session) -> ParkingSlotResponse:
    expire_slot_holds(db)
    slot = _get_slot_orm(slot_id, db)
    if slot.hold_user_id == user.id:
        clear_slot_hold(slot)
        db.commit()
        db.refresh(slot)
    return to_slot_response(slot, db, user)


def list_available_slots(
    db: Session,
    start: datetime,
    end: datetime,
    vehicle_type=None,
    current_user: User | None = None,
) -> list[ParkingSlotResponse]:
    if end <= start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="End time must be after start time",
        )

    expire_overdue_reservations(db)
    expire_slot_holds(db)

    query = db.query(ParkingSlot).filter(
        ParkingSlot.status == SlotStatus.AVAILABLE
    )
    if vehicle_type is not None:
        query = query.filter(ParkingSlot.vehicle_type == vehicle_type)

    candidates = query.order_by(ParkingSlot.floor, ParkingSlot.slot_number).all()
    available: list[ParkingSlotResponse] = []
    now = utcnow()

    for slot in candidates:
        if hold_is_active(slot, now) and (
            current_user is None or slot.hold_user_id != current_user.id
        ):
            continue
        if slot_has_overlap(db, slot.id, start, end):
            continue
        available.append(
            to_slot_response(slot, db, current_user, start, end)
        )

    return available
