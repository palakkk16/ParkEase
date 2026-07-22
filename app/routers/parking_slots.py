from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_db
from app.models.enums import SlotStatus, VehicleType
from app.models.user import User
from app.schemas.parking_slot_schema import (
    ParkingSlotCreate,
    ParkingSlotResponse,
    ParkingSlotUpdate,
)
from app.services import parking_service

router = APIRouter(prefix="/parking-slots", tags=["Parking Slots"])


@router.post(
    "/",
    response_model=ParkingSlotResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_slot(
    payload: ParkingSlotCreate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return parking_service.create_slot(payload, db)


@router.get("/", response_model=list[ParkingSlotResponse])
def list_slots(
    floor: int | None = None,
    vehicle_type: VehicleType | None = None,
    status: SlotStatus | None = None,
    start: datetime | None = None,
    duration_hours: int | None = Query(default=None, ge=1, le=23),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    window_start = start
    window_end = None
    if start is not None and duration_hours is not None:
        window_end = start + timedelta(hours=duration_hours)
    return parking_service.list_slots(
        db,
        current_user=current_user,
        floor=floor,
        vehicle_type=vehicle_type,
        status=status,
        window_start=window_start,
        window_end=window_end,
    )


@router.get("/available", response_model=list[ParkingSlotResponse])
def available_slots(
    start: datetime = Query(...),
    duration_hours: int = Query(..., ge=1, le=23),
    vehicle_type: VehicleType | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    end = start + timedelta(hours=duration_hours)
    return parking_service.list_available_slots(
        db, start, end, vehicle_type, current_user=current_user
    )


@router.post("/{slot_id}/hold", response_model=ParkingSlotResponse)
def hold_slot(
    slot_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return parking_service.place_hold(slot_id, current_user, db)


@router.post("/{slot_id}/release-hold", response_model=ParkingSlotResponse)
def release_slot_hold(
    slot_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return parking_service.release_hold(slot_id, current_user, db)


@router.get("/{slot_id}", response_model=ParkingSlotResponse)
def get_slot(
    slot_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return parking_service.get_slot(slot_id, db, current_user)


@router.put("/{slot_id}", response_model=ParkingSlotResponse)
def update_slot(
    slot_id: int,
    payload: ParkingSlotUpdate,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return parking_service.update_slot(slot_id, payload, db)


@router.patch("/{slot_id}/maintenance", response_model=ParkingSlotResponse)
def mark_maintenance(
    slot_id: int,
    enable: bool = True,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return parking_service.set_maintenance(slot_id, enable, db)


@router.delete("/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_slot(
    slot_id: int,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    parking_service.delete_slot(slot_id, db)
