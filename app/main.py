from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse

from app.database import SessionLocal
from app.routers import (
    auth,
    billing,
    dashboard,
    parking_slots,
    reservations,
    users,
    vehicles,
)
from app.services.auth_service import seed_admin_if_missing
from app.services.seed_service import seed_slots_if_empty

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db = SessionLocal()
    try:
        seed_admin_if_missing(db)
        seed_slots_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(title="ParkEase API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(vehicles.router)
app.include_router(parking_slots.router)
app.include_router(reservations.router)
app.include_router(billing.router)
app.include_router(dashboard.router)


@app.get("/")
def root():
    return RedirectResponse(url="/app/")


@app.get("/app")
@app.get("/app/")
def frontend_index():
    index = FRONTEND_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(
        index,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
        },
    )


@app.get("/app/{file_path:path}")
def frontend_assets(file_path: str):
    target = (FRONTEND_DIR / file_path).resolve()
    if not str(target).startswith(str(FRONTEND_DIR.resolve())):
        raise HTTPException(status_code=404, detail="Not found")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(
        target,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
        },
    )
