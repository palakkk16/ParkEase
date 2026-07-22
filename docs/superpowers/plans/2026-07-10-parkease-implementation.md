# ParkEase Full Backend Implementation Plan

> **For agentic workers:** Execute inline in this session. Valere rules: do NOT git commit/push. Skip commit steps.

**Goal:** Complete the ParkEase FastAPI backend (auth, vehicles, slots, reservations, QR, billing, dashboard) as a runnable learning reference.

**Architecture:** Layered routers → services → SQLAlchemy models; JWT auth; lazy reservation expiry; admin seed from env.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Passlib, python-jose, qrcode/Pillow

---

## File map

Create/modify per `docs/superpowers/specs/2026-07-10-parkease-design.md`.

### Task order

1. Auth complete (login, me, dependencies, admin seed, config)
2. Models + Alembic migration
3. Vehicles
4. Parking slots
5. Reservations + QR + check-in/out + expiry
6. Billing + dashboard + admin users
7. Wire main.py, .env.example, README

Verification: `uvicorn app.main:app --reload` + hit `/docs`.
