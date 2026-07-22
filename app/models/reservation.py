from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import PaymentMethod, PaymentStatus, ReservationStatus

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.vehicle import Vehicle
    from app.models.parking_slot import ParkingSlot


class Reservation(Base):
    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="RESTRICT"),
        index=True,
    )
    slot_id: Mapped[int] = mapped_column(ForeignKey("parking_slots.id"), index=True)

    reservation_start: Mapped[datetime] = mapped_column(DateTime)
    reservation_end: Mapped[datetime] = mapped_column(DateTime)
    qr_token: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    status: Mapped[ReservationStatus] = mapped_column(
        default=ReservationStatus.RESERVED
    )

    check_in_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    check_out_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    total_amount: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 2), nullable=True
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        default=PaymentStatus.PENDING
    )
    payment_method: Mapped[Optional[PaymentMethod]] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )

    user: Mapped["User"] = relationship(back_populates="reservations")
    vehicle: Mapped["Vehicle"] = relationship(back_populates="reservations")
    slot: Mapped["ParkingSlot"] = relationship(back_populates="reservations")
