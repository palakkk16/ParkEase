from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.routers.reservations import _response
from app.schemas.reservation_schema import (
    BillResponse,
    CheckoutBillResponse,
    PaymentRequest,
    RazorpayOrderResponse,
    RazorpayVerifyRequest,
    ReservationResponse,
)
from app.services import reservation_service

router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/reservations/{reservation_id}", response_model=BillResponse)
def view_bill(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return reservation_service.get_bill(reservation_id, current_user, db)


@router.post(
    "/reservations/{reservation_id}/pay",
    response_model=ReservationResponse,
)
def mark_paid(
    reservation_id: int,
    payload: PaymentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Cash collection by admin only. Card/UPI use Razorpay verify."""
    reservation = reservation_service.mark_paid(
        reservation_id,
        payload.payment_method,
        current_user,
        db,
    )
    return _response(reservation, db)


@router.get("/checkout/{qr_token}", response_model=CheckoutBillResponse)
def checkout_by_token(qr_token: str, db: Session = Depends(get_db)):
    """Public checkout — open from payment QR after gate check-out."""
    return reservation_service.get_checkout_by_token(qr_token, db)


@router.post(
    "/checkout/{qr_token}/pay",
    response_model=ReservationResponse,
)
def pay_by_token(
    qr_token: str,
    payload: PaymentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Gate staff confirms UPI/cash after verifying money received — not public."""
    reservation = reservation_service.mark_paid_by_token(
        qr_token,
        payload.payment_method,
        current_user,
        db,
    )
    return _response(reservation, db)


@router.post(
    "/checkout/{qr_token}/razorpay-order",
    response_model=RazorpayOrderResponse,
)
def create_razorpay_order(qr_token: str, db: Session = Depends(get_db)):
    return reservation_service.create_razorpay_order(qr_token, db)


@router.post(
    "/checkout/{qr_token}/razorpay-verify",
    response_model=ReservationResponse,
)
def verify_razorpay_payment(
    qr_token: str,
    payload: RazorpayVerifyRequest,
    db: Session = Depends(get_db),
):
    reservation = reservation_service.verify_razorpay_payment(
        qr_token,
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
        db,
    )
    return _response(reservation, db)


@router.get("/checkout/{qr_token}/payment-qr")
def payment_page_qr(qr_token: str, db: Session = Depends(get_db)):
    png = reservation_service.payment_page_qr_png(qr_token, db)
    return Response(content=png, media_type="image/png")


@router.get("/checkout/{qr_token}/upi-qr")
def upi_qr(qr_token: str, db: Session = Depends(get_db)):
    png = reservation_service.upi_qr_png(qr_token, db)
    return Response(content=png, media_type="image/png")
