from datetime import datetime, timedelta
from decimal import Decimal

from fastapi import HTTPException, status

from app.config import settings

# Flat parking fees by stay length (hours). Max stay is under 24 hours.
MAX_PARKING_HOURS = 24
FEE_UNDER_5H = Decimal("10.00")
FEE_UNDER_10H = Decimal("20.00")
FEE_UNDER_24H = Decimal("30.00")


def app_now() -> datetime:
    """Local server time — matches datetime-local values from the UI."""
    return datetime.now().replace(microsecond=0)


def utcnow() -> datetime:
    # Used across services; kept as local "app now" so booking UI times match.
    return app_now()


def check_in_deadline(reservation_start: datetime) -> datetime:
    return reservation_start + timedelta(minutes=settings.CHECK_IN_GRACE_MINUTES)


def ranges_overlap(
    start_a: datetime,
    end_a: datetime,
    start_b: datetime,
    end_b: datetime,
) -> bool:
    return start_a < end_b and start_b < end_a


def hours_between(start: datetime, end: datetime) -> Decimal:
    seconds = (end - start).total_seconds()
    if seconds <= 0:
        return Decimal("0")
    return (Decimal(str(seconds)) / Decimal(3600)).quantize(Decimal("0.01"))


def fee_for_hours(hours: Decimal) -> Decimal:
    """
    < 5h → ₹10
    5h–<10h → ₹20
    10h–<24h → ₹30
    ≥ 24h → not allowed
    """
    if hours < 0:
        hours = Decimal("0")
    if hours >= MAX_PARKING_HOURS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parking cannot exceed 24 hours",
        )
    if hours < 5:
        return FEE_UNDER_5H
    if hours < 10:
        return FEE_UNDER_10H
    return FEE_UNDER_24H


def calculate_bill(
    reservation_start: datetime,
    reservation_end: datetime,
    check_out_time: datetime,
    price_per_hour: Decimal | None = None,
    check_in_time: datetime | None = None,
) -> tuple[Decimal, Decimal, Decimal]:
    """
    Flat tier fee from actual stay (check-in → check-out).
    Returns (base, overtime=0, total).
    """
    del price_per_hour  # hourly pricing retired
    stay_start = check_in_time or reservation_start
    hours = hours_between(stay_start, check_out_time)
    if hours <= 0:
        hours = hours_between(reservation_start, reservation_end)
    fee = fee_for_hours(hours)
    zero = Decimal("0.00")
    return fee, zero, fee


def estimate_fee_for_duration_hours(duration_hours: int | Decimal) -> Decimal:
    hours = Decimal(str(duration_hours))
    return fee_for_hours(hours)
