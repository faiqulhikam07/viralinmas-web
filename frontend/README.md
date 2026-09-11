# VIRALINMAS Frontend

Dashboard Next.js untuk control plane internal VIRALINMAS. Baca
[`../README.md`](../README.md) untuk project overview dan
[`../docs/design/DESIGN.md`](../docs/design/DESIGN.md) untuk pola UI.

## Stack

- Next.js 15 App Router
- React 19
- TypeScript
- Recharts
- ESLint

Repository ini tidak memakai Tailwind CSS.

## Setup

```bash
cp .env.local.example .env.local
npm ci
```

Development:

```bash
npm run dev
```

Buka `http://localhost:3000`.

`NEXT_PUBLIC_API_BASE_URL`:

- development: `http://localhost:8000/api/v1`;
- production: `/api/v1`.

## Validate

```bash
npm run lint
npm run build
```

## Struktur

```text
app/          routes dan global CSS
components/   shared UI
lib/          API clients, types, formatters, environment helpers
```

Authentication menggunakan session cookie yang dikelola backend. Jangan
menaruh bot token, database credential, atau server-side secret dalam variable
`NEXT_PUBLIC_*`.
