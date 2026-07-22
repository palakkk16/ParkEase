from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.database import get_db
from app.models.user import User
from app.schemas.reservation_schema import DashboardStats, SlotOccupancyItem
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStats)
def stats(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return dashboard_service.get_dashboard_stats(db)


@router.get("/occupancy", response_model=list[SlotOccupancyItem])
def occupancy(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return dashboard_service.get_live_occupancy(db)
