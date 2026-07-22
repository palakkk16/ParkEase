from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session, joinedload

from app.auth.dependencies import get_current_user, require_admin
from app.database import get_db
from app.models.enums import ReservationStatus
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.reservation_schema import (
    QRCheckRequest,
    ReservationCreate,
    ReservationResponse,
)
from app.services import reservation_service

router = APIRouter(prefix="/reservations", tags=["Reservations"])


def _load(reservation: Reservation, db: Session) -> Reservation:
    return (
        db.query(Reservation)
        .options(
            joinedload(Reservation.slot),
            joinedload(Reservation.vehicle),
        )
        .filter(Reservation.id == reservation.id)
        .one()
    )


def _response(reservation: Reservation, db: Session) -> ReservationResponse:
    return ReservationResponse.from_orm_reservation(_load(reservation, db))


@router.post(
    "/",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
)
def reserve(
    payload: ReservationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation = reservation_service.create_reservation(payload, current_user, db)
    return _response(reservation, db)


@router.get("/", response_model=list[ReservationResponse])
def my_reservations(
    status_filter: ReservationStatus | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = reservation_service.list_user_reservations(
        current_user, db, status_filter
    )
    return [_response(row, db) for row in rows]


@router.get("/all", response_model=list[ReservationResponse])
def all_reservations(
    status_filter: ReservationStatus | None = None,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = reservation_service.list_all_reservations(db, status_filter)
    return [_response(row, db) for row in rows]


@router.get("/by-token/{qr_token}", response_model=ReservationResponse)
def get_by_qr_token(
    qr_token: str,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin gate lookup — preview booking before check-in/out."""
    reservation_service.expire_overdue_reservations(db)
    reservation = (
        db.query(Reservation)
        .options(
            joinedload(Reservation.slot),
            joinedload(Reservation.vehicle),
        )
        .filter(Reservation.qr_token == qr_token)
        .first()
    )
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid QR token",
        )
    return ReservationResponse.from_orm_reservation(reservation)


@router.post("/check-in", response_model=ReservationResponse)
def check_in(
    payload: QRCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation = reservation_service.check_in(
        payload.qr_token, current_user, db
    )
    return _response(reservation, db)


@router.post("/check-out", response_model=ReservationResponse)
def check_out(
    payload: QRCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation = reservation_service.check_out(
        payload.qr_token, current_user, db
    )
    return _response(reservation, db)


@router.get("/{reservation_id}", response_model=ReservationResponse)
def get_reservation(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation = reservation_service.get_reservation(reservation_id, db)
    reservation_service.assert_can_access(reservation, current_user)
    return _response(reservation, db)


@router.get("/{reservation_id}/qr")
def get_qr(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    png = reservation_service.get_qr_image(reservation_id, current_user, db)
    return Response(content=png, media_type="image/png")


@router.post("/{reservation_id}/cancel", response_model=ReservationResponse)
def cancel(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reservation = reservation_service.cancel_reservation(
        reservation_id, current_user, db
    )
    return _response(reservation, db)


