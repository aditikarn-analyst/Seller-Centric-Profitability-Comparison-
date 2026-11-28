# Marketplace Profitability Analyzer (MPA)

**A Seller-Centric, Source-Verified Multi-Platform E-Commerce Profitability Comparison System**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.8-3178C6?logo=typescript&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?logo=postgresql&logoColor=white)
![Fee Dataset](https://img.shields.io/badge/Fee_Dataset-2026.08-6366F1)

---

## Live Deployment

| Service | Hosting | URL |
|---|---|---|
| **Web Application** | Vercel (TanStack Start SSR) | https://seller-centric-profitability-compar.vercel.app |
| **Backend API** | Render (FastAPI) | https://seller-centric-profitability-comparison-1.onrender.com |
| **Interactive API Docs** | Swagger / OpenAPI | https://seller-centric-profitability-comparison-1.onrender.com/docs |
| **Health & Readiness** | Render → Neon PostgreSQL | `/health` · `/health/ready` |

> **Note:** Render's free tier spins down after ~15 minutes of inactivity; the first request after idle may take ~30–50 seconds to cold-start.

---

## Overview

Third-party sellers on Indian e-commerce marketplaces face fragmented, opaque, and frequently revised fee schedules spanning commissions (referral fees), fixed/closing fees, logistics/shipping charges, payment collection fees, and statutory 18% GST on platform services.

**Marketplace Profitability Analyzer (MPA)** is a **seller-side decision support system** that evaluates a single product's economics across Indian marketplaces (**Amazon India**, **Flipkart**, and **Meesho**) and surfaces:

- **Itemized marketplace fee breakdowns** with per-component provenance (`VERIFIED`, `PARTIALLY_VERIFIED`, `NOT_PUBLICLY_VERIFIABLE`) and clickable source citations.
- **Range-honest profitability** — published fee ranges are preserved as `[min, max]` profit bands and never collapsed into fabricated midpoints.
- **Conservative recommendation policy** — marketplaces with undisclosed or unbounded fees are shown transparently for reference but excluded from definitive winner ranking.
- **Interactive Revenue-to-Profit Waterfall Chart** — visualize worst-case and best-case fee deductions from selling price to net profit.
- **Authenticated Comparison History** — sellers can register, log in, automatically persist source-verified comparisons, and review past runs.

---

## Key Features

### Core Profitability & Research Integrity
- **Normalized Component Fee Engine (`fee_components`):** Each fee line (commission, fixed fee, shipping, payment, GST) carries its own `value_kind` (`PERCENT`, `EXACT`, `RANGE`, `NOT_VERIFIABLE`), `verification_status`, `source_type`, `source_url`, `last_verified` date, and `dataset_version`.
- **Exact Monetary Arithmetic (No Floating Point):** Every calculation uses Python `decimal.Decimal` with per-line `ROUND_HALF_UP`, stored via a custom dialect-aware `ExactNumeric` column type (`NUMERIC` on PostgreSQL, exact decimal `TEXT` on SQLite) and serialized as JSON strings over the API.
- **Statutory Tax Separation:** 18% GST is calculated strictly on the marketplace fee base (per CGST Act, 2017) and reconciled line-by-line with total fees.
- **Transparent Uncertainty:** Explicitly distinguishes a verified `0%` fee (e.g., Meesho 0% commission, Amazon 0% referral ≤ ₹1,000) from `NOT_PUBLICLY_VERIFIABLE` fees and missing data rows.

### Full-Stack Application Capabilities
- **Dynamic Catalog APIs:** Categories (`GET /api/v1/product-categories`) and marketplace metadata (`GET /api/v1/platforms`) are served dynamically from the backend.
- **Persistent Research History:** Authenticated comparisons on `POST /api/v1/compare/research` persist to `research_comparisons` and are browsable with pagination and expandable breakdowns on `/history`.
- **JWT Authentication & Security Hardening:** Bcrypt password hashing (enforcing bcrypt's 72-byte UTF-8 boundary cleanly), normalized email validation, HS256 JWT bearer tokens, automatic 401 session-expiry logout on the frontend, admin-only RBAC on `POST /api/v1/fee-rules`, and strict production secret validation.
- **Legacy Engine & Bulk CSV Support (Isolated):** Retains a separate legacy `fee_rules` + `rto_rates` engine (`POST /api/v1/compare`, `POST /api/v1/compare/bulk`, piecewise-linear break-even solver, TCS cash-flow separation, and signed-delta explanations) cleanly isolated from source-verified research calculations.

---

## System Architecture

```mermaid
flowchart LR
    Browser["Browser (Seller)"] -->|HTTPS| Vercel["Vercel\nTanStack Start + React 19\n(TypeScript + Tailwind v4)"]
    Vercel -->|REST JSON + JWT| Render["Render\nFastAPI + Uvicorn\n(Python 3.11)"]
    Render -->|SQLAlchemy 2.0 + psycopg2| Neon[("Neon\nPostgreSQL")]

    subgraph Backend["Backend Clean Architecture"]
        direction TB
        API["API Layer (api/v1/routes)"] --> SVC["Services Layer\n(component_engine, fee_engine,\ntax_calculator, breakeven)"]
        SVC --> REPO["Repositories Layer\n(batch queries, no N+1)"]
        REPO --> ORM["SQLAlchemy 2.0 Models\n& Alembic Migrations"]
    end
```

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript 5.8, TanStack Start 1.170, TanStack Router, Vite 8, Nitro (Vercel preset), Tailwind CSS v4, Recharts, Axios, Lucide React |
| **Backend** | Python 3.11, FastAPI 0.115, Uvicorn, Pydantic v2, `pydantic-settings`, PyJWT, bcrypt, Pandas (bulk CSV path only) |
| **Database** | PostgreSQL (Neon in production), SQLite (local dev & unit tests), SQLAlchemy 2.0, Alembic 1.14, `psycopg2-binary` |
| **Testing & CI** | Pytest (168 tests), FastAPI `TestClient`, ESLint, Prettier, TypeScript `tsc --noEmit`, GitHub Actions CI |
| **Hosting** | Vercel (Frontend), Render (Backend), Neon (Managed PostgreSQL) |

---

## Project Structure

```text
.
├── .github/workflows/ci.yml        # GitHub Actions CI (backend pytest + migrations, frontend typecheck/lint/build)
├── backend/
│   ├── alembic/                    # Sequential PostgreSQL & SQLite schema migrations
│   ├── app/
│   │   ├── api/v1/routes/          # auth, catalog, compare, fee_rules, products
│   │   ├── core/                   # config, constants, dataset_metadata, logging, money, platform_types, security
│   │   ├── db/                     # base, session (pool resilience + readiness), ExactNumeric types, idempotent seeders
│   │   ├── models/                 # User, Product, Platform, FeeComponent, ResearchComparison, FeeRule, RtoRate, Comparison
│   │   ├── repositories/           # Batch-optimized data access layer
│   │   ├── schemas/                # Pydantic v2 request validation & exact-string serializers
│   │   └── services/               # ComponentComparisonEngine, ComparisonEngine, tax, RTO, breakeven, explainer
│   ├── tests/                      # 168 unit, integration, security, boundary, and migration tests
│   ├── validation/                 # Empirical deviation-report harness
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/mpa/         # Navbar, PageBackdrop, RecommendationBanner, ResultCard, WaterfallChart
│   │   ├── context/AuthContext.tsx # JWT auth state & 401 expiry listener
│   │   ├── lib/api.ts              # Axios client, bearer interceptor, TypeScript API contracts
│   │   └── routes/                 # /, /history, /login, /register, __root
│   └── package.json
├── DATA_SOURCES.md                 # Full provenance table for fee dataset 2026.08
├── DEPLOYMENT.md                   # Neon + Render + Vercel deployment guide
├── README_updated.md               # Extended academic specification & literature review
├── docs/ADDENDUM.md                # API & architecture design addendum
└── render.yaml                     # Render Blueprint configuration
```

---

## Fee Data Methodology & Disclaimer

> **Data Statement:** Marketplace fees change frequently and are not exposed via public APIs. This system uses **manually source-verified fee data** (Dataset **`2026.08`**, collected and verified **2026-08-09**) and **does not represent a live marketplace fee feed**. Always verify current seller fee schedules before commercial decisions.

| Marketplace | Commission | Fixed / Closing | Shipping | Payment | Status Summary |
|---|---|---|---|---|---|
| **Amazon India** | 0% (≤ ₹1,000, verified on 4 categories); range or unverifiable (> ₹1,000) | ≥ ₹1 (open) | ≥ ₹37 (open) | Not publicly disclosed | Shown for reference; excluded from definitive ranking until payment & upper bounds are disclosed |
| **Flipkart** | 0% (< ₹1,000, eligible sellers); login-gated (≥ ₹1,000) | ₹8–35 | ≥ ₹0 (open) | ~2% | Shown for reference; excluded when shipping upper bound or ≥ ₹1,000 commission is unbounded |
| **Meesho** | 0% (secondary corroborated) | ₹25–30 | ₹27–120 | 0% | Fully upper-bounded range → eligible for definitive ranking |
| **GST (All)** | Statutory **18%** on marketplace fee base (CGST Act, 2017) | — | — | — | Calculated automatically and reconciled in breakdown |

Full citations and verification statuses are documented in [DATA_SOURCES.md](DATA_SOURCES.md).

---

## API Overview (`/api/v1`)

All monetary values are returned as **exact decimal strings** (e.g., `"487.64"`), never JSON floats.

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | Public | Fast liveness check |
| `GET` | `/health/ready` | Public | Live database connectivity readiness probe |
| `POST` | `/api/v1/auth/register` | Public | Register a new seller account |
| `POST` | `/api/v1/auth/login` | Public | Authenticate and receive JWT access token |
| `GET` | `/api/v1/auth/me` | Bearer | Current authenticated seller profile |
| `GET` | `/api/v1/product-categories` | Public | Supported source-verified categories & marketplace mappings |
| `GET` | `/api/v1/platforms` | Public | Active marketplace catalog (`?verified_only=true`, `?include_d2c=true`) |
| `POST` | `/api/v1/compare/research` | Optional | **Primary:** Source-verified comparison (persists when authenticated) |
| `GET` | `/api/v1/comparisons/research` | Bearer | Paginated source-verified comparison history |
| `POST` | `/api/v1/products` / `GET` | Bearer | Save and list seller products (paginated) |
| `POST` | `/api/v1/compare` | Optional | Legacy illustrative `fee_rules` comparison (with RTO, TCS, break-even) |
| `POST` | `/api/v1/compare/bulk` | Bearer | Bulk CSV comparison (up to 500 rows / 2 MB max, legacy engine) |
| `GET` | `/api/v1/comparisons` | Bearer | Legacy comparison history (paginated, enriched with names) |
| `GET` / `POST` | `/api/v1/fee-rules` | Bearer / Admin | List active legacy rules; insert effective-dated rule (admin-only) |

---

## Local Development Setup

### Prerequisites
- Python **3.11+**
- Node.js **20+** and `npm`

### 1. Backend
```bash
python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt

cp backend/.env.example backend/.env
cd backend
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload --port 8000
```

API runs at `http://localhost:8000` (Swagger docs at `http://localhost:8000/docs`).

### 2. Frontend
```bash
cd frontend
cp .env.example .env             # sets VITE_API_BASE_URL=http://localhost:8000/api/v1
npm ci
npm run dev
```

Web app runs at `http://localhost:8080`.

---

## Testing & Verification

### Backend (168 Pytest Tests)
```bash
cd backend
DATABASE_URL=sqlite:///:memory: pytest
```
Covers exact `Decimal` arithmetic, tax/RTO math, piecewise break-even solver, component provenance & financial reconciliation, Amazon ₹1,000 boundary precision, authentication & admin RBAC, bulk CSV hardening, research history persistence, catalog endpoints, and Alembic upgrade/downgrade round-trips.

### Frontend
```bash
cd frontend
npm run typecheck    # TypeScript strict mode (tsc --noEmit)
npm run lint         # ESLint + Prettier
npm run build        # Production build (use NITRO_PRESET=vercel for Vercel output)
```

---

## Deployment

Production runs on **Neon (PostgreSQL) + Render (FastAPI) + Vercel (TanStack Start SSR)**.
See [DEPLOYMENT.md](DEPLOYMENT.md) for full step-by-step environment variables, migration commands, and CORS configuration.

---

## Known Limitations & Future Scope

- **Public Rate-Card Gaps:** Login-gated marketplace rates (e.g., Flipkart ≥ ₹1,000 per-category commissions and Amazon payment fees) remain marked `NOT_PUBLICLY_VERIFIABLE` rather than guessed.
- **Weight & Fulfilment Slabs:** Weight and fulfilment inputs are saved with each comparison; public dataset `2026.08` models logistics as published ranges rather than zone/weight-slab tables.
- **RTO Modelling:** Return-to-origin cost is excluded from the source-verified research engine by default because RTO is a seller/category assumption rather than a published marketplace fee.
- **Future Work:** Authenticated seller-portal fee ingestion, zone/weight-aware shipping slabs, frontend bulk CSV upload UI, and expanded empirical validation against ≥25 official calculator SKUs.

---

## Additional Documentation

- [DATA_SOURCES.md](DATA_SOURCES.md) — Complete fee-component source citations & verification legend
- [DEPLOYMENT.md](DEPLOYMENT.md) — Production deployment guide (Neon, Render, Vercel)
- [README_updated.md](README_updated.md) — Full academic specification, literature review, and research methodology
- [frontend/README.md](frontend/README.md) — Frontend-specific setup and scripts
