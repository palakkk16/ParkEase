# ParkEase — Complete Backend Design

**Date:** 2026-07-10  
**Status:** Approved for implementation (reference build)  
**Stack:** FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, JWT, Passlib, qrcode

## Goal

Build a complete, runnable ParkEase API as a learning reference: auth, vehicles, parking slots, reservations, QR check-in/out, billing, and admin dashboard. The learner can run Swagger (`/docs`), study the patterns, then recreate the project themselves.

## Architecture

Extend the existing layered layout. Routers stay thin; business rules live in services.

```
app/
├── main.py                 # FastAPI app, router includes, startup admin seed
├── config.py               # Settings from .env
├── database.py             # Engine, SessionLocal, Base, get_db
├── auth/
│   ├── security.py         # hash / verify password
│   ├── jwt_handler.py      # create_access_token
│   └── dependencies.py     # get_current_user, require_admin
├── models/
│   ├── user.py             # existing
│   ├── vehicle.py
│   ├── parking_slot.py
│   └── reservation.py
├── schemas/
│   ├── user_schema.py      # existing + role on response where needed
│   ├── vehicle_schema.py
│   ├── parking_slot_schema.py
│   ├── reservation_schema.py
│   └── billing_schema.py
├── routers/
│   ├── auth.py
│   ├── users.py
│   ├── vehicles.py
│   ├── parking_slots.py
│   ├── reservations.py
│   ├── billing.py
│   └── dashboard.py
├── services/
│   ├── auth_service.py     # rename from auth_services.py for consistency
│   ├── vehicle_service.py
│   ├── parking_service.py
│   ├── reservation_service.py
│   ├── qr_service.py
│   ├── billing_service.py
│   └── dashboard_service.py
└── utils/
    └── datetime_utils.py   # optional helpers (UTC now, overlap)
```

**Dependency flow:** `router → service → model/DB`. Auth dependencies inject the current user into routers.

## Decisions (locked)

| Topic | Choice |
|-------|--------|
| Scope | Full API (all modules in the project brief) |
| Structure | Extend current models/schemas/routers/services pattern |
| Reservation expiry | Lazy — expire overdue `Reserved` rows when relevant endpoints run |
| First admin | Seed on startup from `ADMIN_EMAIL` / `ADMIN_PASSWORD` if no admin exists |
| Check-in / check-out | Admin may act on any reservation; user only on their own |
| Slot status | `available` / `occupied` / `maintenance` only — no `reserved` on the slot |
| Out of scope | Docker, Celery/Redis, real payment gateway, frontend |

## Data Models

### User (existing)

- `id`, `name`, `email` (unique), `hashed_password`, `role` (`admin` | `user`), `created_at`
- Relationships: `vehicles`, `reservations`

### Vehicle

- `id`, `user_id` (FK → users), `vehicle_number` (unique), `vehicle_type` (`bike` | `car` | `suv` | `ev`), `vehicle_model` (optional)
- A user may own many vehicles

### ParkingSlot

- `id`, `slot_number` (unique), `floor`, `vehicle_type`, `price_per_hour` (Decimal), `status` (`available` | `occupied` | `maintenance`)
- Availability for booking = slot `status == available` **and** no overlapping active reservation

### Reservation

- `id`, `user_id`, `vehicle_id`, `slot_id`
- `reservation_start`, `reservation_end`
- `qr_token` (UUID string, unique)
- `status`: `reserved` | `checked_in` | `completed` | `cancelled` | `expired`
- `check_in_time`, `check_out_time` (nullable)
- `total_amount` (nullable until checkout / bill generation)
- `payment_status`: `pending` | `paid`
- `payment_method`: `cash` | `card` (nullable until paid)
- `created_at`

**Active reservations** for overlap checks: status in (`reserved`, `checked_in`).

## Business Rules

### Rule 1 — No double booking

Reject create if any active reservation on the same slot overlaps:

```
existing.start < requested.end AND requested.start < existing.end
```

Also reject if slot is `maintenance` or vehicle type does not match slot type. Vehicle must belong to the current user.

### Rule 2 — QR generation

On successful reserve: generate UUID → store as `qr_token` → generate PNG QR encoding **only** that UUID. Return reservation JSON; QR image via a dedicated endpoint (e.g. `GET /reservations/{id}/qr`).

### Rule 3 — Check-in

- Resolve reservation by `qr_token`
- Status must be `reserved` (run lazy expiry first)
- `now` must be in `[reservation_start, reservation_start + 15 minutes]`
- Set `check_in_time`, status → `checked_in`
- Set slot status → `occupied`

### Rule 4 — Check-out

- Resolve by `qr_token`; status must be `checked_in`
- Set `check_out_time`
- Compute bill (Rule 6); set `total_amount`, `payment_status` stays `pending` until mark-paid
- Status → `completed`
- Slot status → `available`

### Rule 5 — Lazy expiry

Before availability / reserve / check-in / list flows that care about status:

- Find `reserved` rows where `now > reservation_start + 15 minutes` and no check-in
- Set status → `expired`
- QR for those rows is invalid thereafter

### Rule 6 — Billing

- Allowed durations at book time: `1, 2, 4, 6, 12` hours  
- `reservation_end = reservation_start + duration`
- Base = `duration_hours * price_per_hour`
- Extra hours (ceil of overtime past `reservation_end`) × `price_per_hour × 1.5`
- `total_amount = base + overtime`
- Payment simulated: `POST` mark paid with method `cash` or `card`

### Rule 7 — History

Users list their reservations filtered by status (or all). Admins can list all.

### Rule 8 — Admin dashboard

Aggregate:

- Total / available / occupied / maintenance slots  
- Active (`reserved` + `checked_in`), completed, expired, cancelled counts  
- Total revenue = sum of `total_amount` where `payment_status == paid`

## API Endpoints

### Auth — `/auth`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/register` | Public | Register user (role always `user`) |
| POST | `/login` | Public | Return JWT access token |
| GET | `/me` | User | Current user profile |

### Users — `/users` (admin)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/` | Admin | List all users |
| GET | `/{user_id}` | Admin | User detail |
| PATCH | `/me` | User | Update own name (optional profile) |

### Vehicles — `/vehicles`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/` | User | Add vehicle |
| GET | `/` | User | List my vehicles |
| GET | `/{id}` | User | Get own vehicle |
| PUT | `/{id}` | User | Update own vehicle |
| DELETE | `/{id}` | User | Delete own vehicle |

### Parking slots — `/parking-slots`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/` | Admin | Create slot |
| GET | `/` | User/Admin | List slots (optional filters: floor, type, status) |
| GET | `/available` | User/Admin | Available for a time window + vehicle type |
| GET | `/{id}` | User/Admin | Slot detail |
| PUT | `/{id}` | Admin | Update slot |
| PATCH | `/{id}/maintenance` | Admin | Mark maintenance / clear |
| DELETE | `/{id}` | Admin | Delete if no active reservations |

### Reservations — `/reservations`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/` | User | Reserve (vehicle_id, slot_id, start, duration_hours) |
| GET | `/` | User | My history (optional status filter) |
| GET | `/all` | Admin | All reservations |
| GET | `/{id}` | Owner/Admin | Detail |
| GET | `/{id}/qr` | Owner/Admin | PNG QR image |
| POST | `/{id}/cancel` | Owner | Cancel if still `reserved` |
| POST | `/check-in` | User/Admin | Body: `{ "qr_token": "..." }` |
| POST | `/check-out` | User/Admin | Body: `{ "qr_token": "..." }` |

Check-in/out authorization: admin any reservation; user only if `reservation.user_id == current_user.id`.

### Billing — `/billing`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/reservations/{id}` | Owner/Admin | Bill / payment details |
| POST | `/reservations/{id}/pay` | Owner/Admin | Mark paid (`payment_method`) |

### Dashboard — `/dashboard`

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/stats` | Admin | Occupancy + reservation counts + revenue |

## Auth Details

- JWT payload: `sub` = user id (string), optional `role`
- `OAuth2PasswordBearer` or Bearer header; `get_current_user` loads User from DB
- `require_admin` dependency raises 403 if role ≠ admin
- Passwords hashed with Passlib bcrypt (existing)
- Fix import mismatch: service module named `auth_service.py`; router imports that name

## Config / Env

Existing: `DATABASE_URL`, `SECRET_KEY`, `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`

Add:

- `ADMIN_EMAIL`
- `ADMIN_PASSWORD`
- `ADMIN_NAME` (optional, default `"Admin"`)
- `CHECK_IN_GRACE_MINUTES` (optional, default `15`)

Provide `.env.example` with placeholders (never commit real `.env`).

## Migrations

- Alembic already has `users` table
- New revision(s) for `vehicles`, `parking_slots`, `reservations` (+ enums)
- Import all models in `alembic/env.py` so autogenerate sees metadata
- Ensure `env.py` uses `settings.DATABASE_URL` (or alembic.ini URL stays in sync)

## Error Handling

Services raise domain exceptions or return clear messages; routers map to HTTP:

- 400 validation / business rule violation (overlap, wrong status, outside check-in window)
- 401 unauthenticated
- 403 forbidden (wrong role / not owner)
- 404 not found
- 409 conflict (duplicate email, vehicle number, slot number)

Prefer explicit `HTTPException` or small custom exception classes — no bare `except Exception` swallowing.

## Testing (lightweight for reference)

- Focus on service-level tests for overlap, billing formula, check-in window, lazy expiry
- Optional FastAPI `TestClient` smoke tests for register → login → reserve flow
- SQLite in-memory acceptable for tests if PostgreSQL enums are handled carefully; otherwise use the project DB

## Implementation Order

1. Finish auth (login, me, dependencies, rename service, admin seed)
2. Vehicles
3. Parking slots (admin CRUD + available query)
4. Reservation create + overlap + QR
5. Cancel, history, lazy expiry
6. Check-in / check-out + slot occupied/available
7. Billing + mark paid
8. Admin dashboard + list users
9. Alembic migration(s), `.env.example`, README run instructions

## Success Criteria

- App starts with `uvicorn app.main:app --reload`
- `/docs` exposes all endpoints
- Admin can manage slots and view dashboard
- User can register vehicles, reserve, get QR, check in/out (own), pay
- Overlap and 15-minute grace rules enforced
- No secrets hardcoded; `.env.example` present
