# Marketplace Profitability Analyzer — Frontend

React 19 + TypeScript + TanStack Start + Tailwind CSS v4 frontend for the **Marketplace Profitability Analyzer**.

## Features

- **Compare (`/`)**: Submit SKU economics to `POST /api/v1/compare/research` (source-verified `fee_components` dataset) with dynamic category loading from `GET /api/v1/product-categories`, a bounded Revenue-to-Profit Waterfall chart (Worst-case / Best-case toggle), conservative recommendation banner, and per-component provenance & source links.
- **Authentication (`/login`, `/register`)**: JWT bearer authentication with automatic 401 session-expiry handling.
- **History (`/history`)**: Authenticated, paginated source-verified comparison history from `GET /api/v1/comparisons/research`.

## Local Development

```bash
cp .env.example .env
npm ci
npm run dev
```

## Quality Checks & Build

```bash
npm run typecheck
npm run lint
npm run build
```

## Production Deployment (Vercel)

Set Root Directory to `frontend` and configure:

- `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api/v1`
- `NITRO_PRESET=vercel`
