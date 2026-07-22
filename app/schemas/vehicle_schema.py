from typing import Optional

from pydantic import BaseModel, Field

from app.models.enums import VehicleType


class VehicleCreate(BaseModel):
    vehicle_number: str = Field(min_length=1, max_length=32)
    vehicle_type: VehicleType
    vehicle_model: Optional[str] = Field(default=None, max_length=100)


class VehicleUpdate(BaseModel):
    vehicle_number: Optional[str] = Field(default=None, min_length=1, max_length=32)
    vehicle_type: Optional[VehicleType] = None
    vehicle_model: Optional[str] = Field(default=None, max_length=100)


class VehicleResponse(BaseModel):
    id: int
    user_id: int
    vehicle_number: str
    vehicle_type: VehicleType
    vehicle_model: Optional[str]

    model_config = {"from_attributes": True}
