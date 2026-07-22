from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import SlotStatus, VehicleType

if TYPE_CHECKING:
    from app.models.reservation import Reservation
    from app.models.user import User


class ParkingSlot(Base):
    __tablename__ = "parking_slots"

    id: Mapped[int] = mapped_column(primary_key=True)
    slot_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    floor: Mapped[int] = mapped_column(Integer)
    vehicle_type: Mapped[VehicleType] = mapped_column()
    price_per_hour: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[SlotStatus] = mapped_column(default=SlotStatus.AVAILABLE)

    hold_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    hold_expires_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime, nullable=True, index=True
    )

    reservations: Mapped[list["Reservation"]] = relationship(back_populates="slot")
    hold_user: Mapped[Optional["User"]] = relationship(foreign_keys=[hold_user_id])
