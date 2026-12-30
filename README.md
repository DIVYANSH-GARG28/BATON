# BATON 2.0 — Battery Accountability & Transfer Operations Network

**From battery tracking to custody accountability** for India's EV battery-swapping ecosystem (2W/3W fleets, swap stations, and operators).

- **Live Staging Demo**: https://baton-one-red.vercel.app/
  - Click **"Fill Demo Account (Synthetic Staging Data)"** on `/login` (`demo@baton.in` / `DemoPassword123!`) and click **Sign in**.
- **Pitch Deck**: [`BATON_2.0_Pitch_Deck.pptx`](./BATON_2.0_Pitch_Deck.pptx)

![BATON 2.0 Live Interface](./docs/images/baton_live.png)

![BATON 2.0 Kiosk Mode](./docs/images/baton_kiosk.png)

---

## Core Architecture & Invariants

1. **Five-Way Custody Separation**: Never collapses `owner_org`, `physical_holder` (`PERSON` or `STATION`), `accountable_org`, `fleet/vehicle` context, and `verification_evidence`.
2. **Atomic Custody Engine**: `SELECT FOR UPDATE` row locking, optimistic `version` checks, partial unique index (`uq_custody_active_per_battery`), and append-only `custody_events`.
3. **Handover & Deterministic Risk Engine**: Both sender-initiated and receiver-initiated handovers, independent dual-party acknowledgements, and deterministic `LOW` / `MEDIUM` / `HIGH` / `CRITICAL` risk classification.
4. **Deterministic Custody Gap Intelligence**: Detects `ACKNOWLEDGMENT_GAP`, `IDENTITY_GAP`, `CONDITION_GAP`, and `RECONCILIATION_GAP` with PostgreSQL `NULLS NOT DISTINCT` deduplication.
5. **Bounded Agentic AI Investigation**: 9 permissioned, tenant-scoped tools, `source_record_ids` verification, and human-gated `ApprovalRequest`s with self-review prevention (`403`).
6. **Offline-First & Kiosk Mode**: IndexedDB provisional queue (`QUEUED` → `SYNCING` → `ACCEPTED` / `CONFLICT` / `REJECTED`) with per-battery ordering, plus a high-contrast station Kiosk Mode.

---

## Tech Stack
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, TanStack Query, React Hook Form + Zod, Lucide Icons
- **Backend**: Python, FastAPI, SQLAlchemy 2.x, Alembic, Pydantic, PyJWT, Argon2 (`pwdlib`)
- **Database & Hosting**: PostgreSQL 16 (Neon Free), Vercel Hobby

---

## Verified Test Coverage
- **Backend (`pytest`)**: 73 passed (28 unit + 45 PostgreSQL integration & security tests)
- **Frontend (`vitest`)**: 11 passed (component & offline sync engine tests)
- **Browser E2E (`playwright`)**: 1 passed (live Chromium against FastAPI + PostgreSQL + Vite)
