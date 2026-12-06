# Coding Standards
- Python 3.12, type hints, `ruff check` + `ruff format`. Routers thin; logic in `application/`; pure logic in `domain/`; side effects in `infrastructure/`.
- TypeScript strict, no `any` (lint-enforced). Server state via TanStack Query; forms via React Hook Form + Zod; small shared UI primitives in `components/ui`.
- Errors: raise `AppError` subclasses in services; the API maps them to JSON.
- Timestamps UTC-aware; IDs UUID4.
