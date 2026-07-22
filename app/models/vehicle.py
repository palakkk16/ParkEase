from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.enums import VehicleType

if TYPE_CHECKING:
    from app.models.user import User
    from app.models.reservation import Reservation


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    vehicle_number: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    vehicle_type: Mapped[VehicleType] = mapped_column()
    vehicle_model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    user: Mapped["User"] = relationship(back_populates="vehicles")
    reservations: Mapped[list["Reservation"]] = relationship(
        back_populates="vehicle",
        passive_deletes=True,
    )
