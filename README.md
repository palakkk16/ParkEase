# ParkEase — Smart Parking Reservation & Management System

Backend API built with FastAPI.

## Setup

```bash
cd ParkEase
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # edit DATABASE_URL, SECRET_KEY, admin credentials
```

Create the database (PostgreSQL), then migrate:

```bash
alembic upgrade head
```

## Run

```bash
uvicorn app.main:app --reload
```

- **App UI:** http://127.0.0.1:8000/app/
- Swagger docs: http://127.0.0.1:8000/docs

Default admin (from `.env`): `admin@parkease.com` / `admin123`

On startup, an admin user is created from `.env` if none exists (`ADMIN_EMAIL` / `ADMIN_PASSWORD`).

## Quick demo (Swagger)

1. **Login** as admin (`/auth/login`) — use form fields: username = email, password = your admin password. Click **Authorize** and paste the token.
2. **Create a parking slot** — `POST /parking-slots/`
3. **Register** a normal user — `POST /auth/register`
4. Login as that user, **add a vehicle** — `POST /vehicles/`
5. **Reserve** — `POST /reservations/` with `vehicle_id`, `slot_id`, `reservation_start`, `duration_hours` (1/2/4/6/12)
6. **Get QR** — `GET /reservations/{id}/qr`
7. After start time: **check-in** / **check-out** with `qr_token`
8. **Pay** — `POST /billing/reservations/{id}/pay`
9. Admin **dashboard** — `GET /dashboard/stats`

## Project layout

```
app/
  auth/          # password hashing, JWT, dependencies
  models/        # SQLAlchemy models
  schemas/       # Pydantic schemas
  routers/       # HTTP endpoints
  services/      # business logic
  utils/         # QR + datetime helpers
```

## Default admin (from .env.example)

- Email: `admin@parkease.local`
- Password: `admin123`

Change these before any real deployment.
