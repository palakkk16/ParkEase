# ParkEase

Smart parking reservation and gate management system.

Drivers book a bay from a theatre-style floor map, get a QR code, check in/out at the gate, and pay a flat fee by scanning a UPI QR. Admins manage occupancy, maintenance, and payment confirmation.

**Stack:** FastAPI · PostgreSQL · SQLAlchemy · Alembic · JWT · vanilla JS SPA

## Features

- **Auth** — JWT login for drivers and admins
- **Vehicles** — register bike / car / SUV / EV
- **Floor map booking** — Floor 1 (two-wheelers), Floor 2 (four-wheelers)
- **Soft hold + countdown** — selecting a bay holds it ~60s so others can’t take it
- **QR gate flow** — check-in / check-out by scanning booking QR
- **Tiered flat fees**
  - Under 5h → ₹10  
  - 5–10h → ₹20  
  - 10–24h → ₹30  
  - Max stay under 24 hours (book up to 23h)
- **UPI checkout** — scan QR to pay; admin confirms **Payment done**
- **Admin tools** — live occupancy (plate, driver, check-in/out), maintenance, add slot, all bookings

## Setup

```bash
cd ParkEase
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:

- `DATABASE_URL` — PostgreSQL connection string  
- `SECRET_KEY` — long random string  
- `UPI_VPA` — your UPI ID for payment QR (e.g. `name@upi`)  
- Optional: `ADMIN_EMAIL` / `ADMIN_PASSWORD`

Create the database, then migrate:

```bash
alembic upgrade head
```

## Run

```bash
uvicorn app.main:app --reload
```

| Link | URL |
|------|-----|
| App UI | http://127.0.0.1:8000/app/ |
| API docs | http://127.0.0.1:8000/docs |

Default admin (from `.env.example`): `admin@parkease.com` / `admin123`  
Change before any real use. On startup, admin is seeded if missing.

## Demo flow (UI)

1. Open `/app/` → register a **user** (or log in as admin for gate tools).
2. **Vehicles** → add a bike (Floor 1) or car (Floor 2).
3. **Book** → tap a green bay (hold timer starts) → confirm booking.
4. **My bookings** → show QR at the gate.
5. Log in as **admin** → **Gate scan** → find token → Check in → later Check out.
6. Checkout page shows **UPI QR** → driver pays → admin taps **Payment done**.
7. **Live occupancy** → see plate, driver, check-in/out per bay.

## Project layout

```
app/
  auth/       # JWT, password hashing, dependencies
  models/     # SQLAlchemy models
  schemas/    # Pydantic schemas
  routers/    # HTTP endpoints
  services/   # business logic
  utils/      # QR + billing helpers
frontend/     # SPA (Book, Gate, Admin, Pay)
alembic/      # DB migrations
```

## Security note

Never commit `.env`. Only `.env.example` belongs in git.
