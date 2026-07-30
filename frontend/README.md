# StockLens frontend

Next.js 15 (App Router) + TypeScript strict + Tailwind + shadcn/ui (zinc). See
[`../front_end.md`](../front_end.md) for the source-of-truth spec.

## Getting started

```bash
npm install
cp .env.local.example .env.local   # adjust NEXT_PUBLIC_API_BASE_URL if needed
npm run dev
```

Open [http://localhost:3000](http://localhost:3000). The backend (FastAPI) is expected at
`http://localhost:8000/api` by default.

## Scripts

```bash
npm run dev      # dev server
npm run build    # production build
npm run start    # serve production build
npm run lint     # eslint
npx tsc --noEmit # typecheck
```

## Structure

- `src/app/` — routes (App Router). Server Components by default.
- `src/components/ui/` — shadcn primitives (generated, base color zinc).
- `src/components/layout/` — sidebar, mobile nav, theme toggle (app chrome).
- `src/components/shared/` — generic page-level building blocks (empty state, page header).
- `src/components/stocklens/` — domain components consuming pre-formatted backend
  data (front_end.md §6). Not created yet — first screen still to be built.
- `src/lib/format.ts` — number formatting (VN price, %, large values, score). Pure
  functions, no business logic.
- `src/lib/api/` — typed fetch client + response types for the FastAPI backend.
