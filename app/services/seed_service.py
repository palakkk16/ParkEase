from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.enums import SlotStatus, VehicleType
from app.models.parking_slot import ParkingSlot
from app.models.reservation import Reservation


# Floor 1 = two-wheelers (bike) — 50 spots
# Floor 2 = four-wheelers (car) — 50 spots
SPOTS_PER_FLOOR = 50
PRICE = "1.00"


def _build_default_slots() -> list[tuple[str, int, VehicleType, str]]:
    slots: list[tuple[str, int, VehicleType, str]] = []
    for i in range(1, SPOTS_PER_FLOOR + 1):
        slots.append((f"B1-{i:02d}", 1, VehicleType.BIKE, PRICE))
    for i in range(1, SPOTS_PER_FLOOR + 1):
        slots.append((f"C2-{i:02d}", 2, VehicleType.CAR, PRICE))
    return slots


DEFAULT_SLOTS = _build_default_slots()


def _create_default_slots(db: Session) -> None:
    for number, floor, vtype, price in DEFAULT_SLOTS:
        db.add(
            ParkingSlot(
                slot_number=number,
                floor=floor,
                vehicle_type=vtype,
                price_per_hour=Decimal(price),
                status=SlotStatus.AVAILABLE,
            )
        )
    db.commit()


def seed_slots_if_empty(db: Session) -> None:
    if db.query(ParkingSlot).count() > 0:
        return
    _create_default_slots(db)


def reset_two_floor_layout(db: Session) -> None:
    """Replace all slots with the 2-floor layout (clears reservations)."""
    db.query(Reservation).delete()
    db.query(ParkingSlot).delete()
    db.commit()
    _create_default_slots(db)
