from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import SlotStatus, VehicleType


class ParkingSlotCreate(BaseModel):
    slot_number: str = Field(min_length=1, max_length=32)
    floor: int
    vehicle_type: VehicleType
    price_per_hour: Decimal = Field(gt=0)
    status: SlotStatus = SlotStatus.AVAILABLE


class ParkingSlotUpdate(BaseModel):
    slot_number: Optional[str] = Field(default=None, min_length=1, max_length=32)
    floor: Optional[int] = None
    vehicle_type: Optional[VehicleType] = None
    price_per_hour: Optional[Decimal] = Field(default=None, gt=0)
    status: Optional[SlotStatus] = None


class ParkingSlotResponse(BaseModel):
    id: int
    slot_number: str
    floor: int
    vehicle_type: VehicleType
    price_per_hour: Decimal
    status: SlotStatus
    # Map display: available | occupied | maintenance | held
    display_status: str = "available"
    held_by_me: bool = False
    hold_expires_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
