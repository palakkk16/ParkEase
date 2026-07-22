from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.enums import ReservationStatus
from app.models.reservation import Reservation
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.vehicle_schema import VehicleCreate, VehicleUpdate


def add_vehicle(payload: VehicleCreate, user: User, db: Session) -> Vehicle:
    number = payload.vehicle_number.upper()
    existing = (
        db.query(Vehicle)
        .filter(Vehicle.vehicle_number == number)
        .first()
    )

    # Reactivate own soft-deleted vehicle with same plate
    if existing and existing.user_id == user.id and not existing.is_active:
        existing.is_active = True
        existing.vehicle_type = payload.vehicle_type
        existing.vehicle_model = payload.vehicle_model
        db.commit()
        db.refresh(existing)
        return existing

    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vehicle number already registered",
        )

    vehicle = Vehicle(
        user_id=user.id,
        vehicle_number=number,
        vehicle_type=payload.vehicle_type,
        vehicle_model=payload.vehicle_model,
        is_active=True,
    )
    db.add(vehicle)
    db.commit()
    db.refresh(vehicle)
    return vehicle


def list_user_vehicles(user: User, db: Session) -> list[Vehicle]:
    return (
        db.query(Vehicle)
        .filter(Vehicle.user_id == user.id, Vehicle.is_active.is_(True))
        .order_by(Vehicle.id)
        .all()
    )


def get_user_vehicle(vehicle_id: int, user: User, db: Session) -> Vehicle:
    vehicle = (
        db.query(Vehicle)
        .filter(
            Vehicle.id == vehicle_id,
            Vehicle.user_id == user.id,
            Vehicle.is_active.is_(True),
        )
        .first()
    )
    if not vehicle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )
    return vehicle


def update_vehicle(
    vehicle_id: int,
    payload: VehicleUpdate,
    user: User,
    db: Session,
) -> Vehicle:
    vehicle = get_user_vehicle(vehicle_id, user, db)
    data = payload.model_dump(exclude_unset=True)

    if "vehicle_number" in data and data["vehicle_number"] is not None:
        number = data["vehicle_number"].upper()
        conflict = (
            db.query(Vehicle)
            .filter(
                Vehicle.vehicle_number == number,
                Vehicle.id != vehicle.id,
            )
            .first()
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Vehicle number already registered",
            )
        data["vehicle_number"] = number

    for key, value in data.items():
        setattr(vehicle, key, value)

    db.commit()
    db.refresh(vehicle)
    return vehicle


def delete_vehicle(vehicle_id: int, user: User, db: Session) -> None:
    vehicle = get_user_vehicle(vehicle_id, user, db)

    active = (
        db.query(Reservation)
        .filter(
            Reservation.vehicle_id == vehicle.id,
            Reservation.status.in_(
                [ReservationStatus.RESERVED, ReservationStatus.CHECKED_IN]
            ),
        )
        .first()
    )
    if active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete this vehicle while it has an active booking. Cancel or complete the booking first.",
        )

    # Soft delete — keeps booking history intact
    vehicle.is_active = False
    db.commit()
