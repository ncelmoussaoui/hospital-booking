# Hospital Booking – Frontend

React + TypeScript app (built with [Vite](https://vite.dev)) for the
[Hospital Booking API](../README.md). All data comes from the real API — no mock data.

## Run locally

Requirements: Node.js 24 and the backend running on `http://127.0.0.1:8000`
(see the main README).

```bash
cd frontend
npm install
npm run dev        # → http://localhost:5173
```

The API address is set in `.env.development` (`VITE_API_URL`).
⚠️ Everything prefixed with `VITE_` ends up in the browser — never put secrets there.

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | development server with hot reload |
| `npm test` | run the tests once (Vitest + Testing Library) |
| `npm run test:watch` | re-run tests on every change |
| `npm run lint` | check code rules (Oxlint) |
| `npm run build` | type-check (TypeScript) and build to `dist/` |

## Structure

```
src/
├── api/
│   ├── client.ts      apiFetch(): API address, error handling (ApiError with HTTP status)
│   ├── endpoints.ts   one function per API endpoint
│   └── types.ts       response types (same fields as the backend "…Read" schemas)
├── hooks/
│   └── queries.ts     data loading with TanStack Query (loading, errors, caching)
├── components/        reusable UI parts (e.g. ApiStatus)
├── pages/             full pages (e.g. HomePage)
├── test/              test setup and helpers (fake fetch, render with query client)
├── App.tsx            layout: header, page, footer
└── main.tsx           entry point
```
