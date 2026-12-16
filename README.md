# Train Delay Certification Platform (DelayProof)

Train Delay Certificate Platform (DelayProof) generates verifiable certificates for passengers affected by train delays, integrating live RailRadar timing data with secure, auditable PDF generation.

## Architecture

React frontend → FastAPI backend → PostgreSQL → RailRadar REST API.

- **Frontend (`frontend/`):** React 19, Vite, Tailwind CSS 4, Lucide icons. Pages: dashboard, certificate generation, certificate list, public verification.
- **Backend (`backend/`):** FastAPI + SQLAlchemy.
  - `app/routes/` — endpoints: `/api/check-delay`, `/api/delays`, `/api/certificates`, `/api/verify/{id}`, `/api/stations`.
  - `app/services/` — `delay_service` (RailRadar verification + delay math), `certificate_service` (issuance, eligibility, verification), `pdf_service` (ReportLab), `qr_service`, `railradar_client`.
  - `app/models.py` — `DelayRecord`, `DelayCertificate`.
  - `scripts/` — dev tools (station dataset builder, live RailRadar API smoke test).
- **External data:** RailRadar REST API (live train status). Provider endpoint reference converted to Markdown lives in `docs/`.

## RailRadar Integration Rules

- Used strictly for live train running status; only explicitly **observed** arrival timing data is accepted.
- Auth: `Authorization: Bearer <RAILRADAR_API_KEY>` header.
- Eligibility: a certificate is issued **only** for RailRadar-verified delays of **10+ minutes**, enforced at the service boundary.
- Delay figures are **rounded to the nearest minute** (`delay_service._minutes_late`), matching RailRadar's own `delayArrival` field, so a certificate never disagrees with the number the provider displays. Rounding is applied in all three delay-computation paths, not just the RailRadar one.
- Every check stores structured audit metadata (provider, endpoint, request/response summary) in `DelayRecord.reason`.
- `DEMO_MODE=True` mocks a 45-minute delay for local testing; demo certificates are distinctly labelled `demo_verified` in the database, API responses, PDFs, and verification endpoints.

## 1. Local Development Setup

**Backend (uv, no Docker required):**

1. From the project root: `uv venv && uv pip install -r backend/requirements.txt`
2. `cp backend/.env.example backend/.env` and configure it. For a non-Docker run set `POSTGRES_HOST=localhost` (needs a local PostgreSQL), or use a dev database via `DATABASE_URL` (e.g. `sqlite:///./dev.db` — dev only; tests use in-memory SQLite).
3. `source .venv/bin/activate`, then from `backend/`: `uvicorn app.main:app --reload`

**Backend (Docker):**

1. Navigate to `backend/`, copy `.env.example` to `.env`, configure `POSTGRES_*` and `RAILRADAR_API_KEY`.
2. `docker-compose up` (backend on :8000, PostgreSQL 16).

**Frontend:**

1. Navigate to `frontend/`.
2. `npm install`
3. `npm run dev` (set `VITE_API_BASE_URL` in `frontend/.env` if the API is not on `http://127.0.0.1:8000`).

## 2. Demo Mode Setup

- To run without a RailRadar API key: set `DEMO_MODE=True` in `backend/.env` and restart the backend.
- Demo certificates are explicitly labelled "DEMO / MOCK VERIFIED" in PDFs and system logs and are distinguished from real railway-verified records.

## 3. Project Status

- Backend: **58 pytest tests passing** (mocked RailRadar scenarios, certificate/PDF/QR, demo-vs-real separation, fail-closed config errors, minute-rounding parity with RailRadar) — run from `backend/`: `uv run pytest tests/`.
- Frontend: `npm run build` and `npm run lint` clean.
- Pending: **Phase 3 — final deployment configuration and execution.**

### Live API end-to-end test

The pytest suite mocks RailRadar. `backend/scripts/live_e2e_test.py` does the opposite — it
drives a running backend against the **real** provider. Start the backend with
`DEMO_MODE=False`, then from `backend/`:

```bash
../.venv/bin/python scripts/live_e2e_test.py
```

It discovers a currently-live train, picks a station RailRadar reports ≥10 minutes late, runs
the full check-delay → certificate → public-verify → PDF flow, then **independently re-fetches
live status** to prove the delay on the issued certificate matches RailRadar's observed
timestamps. It also confirms a sub-10-minute journey is refused and that no certificate is
persisted for it.

Costs about 2–4 RailRadar requests per run and aborts if the monthly balance falls below 20
(`--min-quota`). Off-peak there may be no train late enough to certify — RailRadar only
certifies observed data, so that is correct behaviour, not a failure.

## 4. Production Deployment Requirements

- **HTTPS:** reverse proxy (e.g. Nginx + Let's Encrypt) for SSL termination in front of FastAPI.
- **CORS:** set `ALLOWED_ORIGINS` (comma-separated production domains) — the app already reads it; replace the default `*` wildcard.
- **Storage:** migrate `generated_certificates/` from local disk to S3/object storage for scaling and durability.
- **Database:** managed PostgreSQL with connection pooling and SSL/TLS.
- **Secrets:** secure secret injection (e.g. Vault, cloud secret manager) instead of raw `.env` files.
- **Images:** drop `--reload` and source-volume mounts from the Dockerfile/compose for production builds.

## 5. Environment Variables

| Variable | Purpose | Required |
| :--- | :--- | :--- |
| `POSTGRES_USER` | DB username | Yes |
| `POSTGRES_PASSWORD` | DB password | Yes |
| `POSTGRES_DB` | DB name | Yes |
| `RAILRADAR_API_KEY` | API auth token (free tier: 100 req/month, 10/min) | Yes (if `DEMO_MODE=False`) |
| `DEMO_MODE` | Mocking mode | Optional (default `False`) |
| `ALLOWED_ORIGINS` | CORS allowlist (comma-separated) | Production |
| `VERIFICATION_BASE_URL` | Public base URL used in verification links | Optional |
| `VITE_API_BASE_URL` | Frontend API URL | Yes |

## 6. Security Considerations

- Never commit `.env` files to Git (root `.gitignore` enforces this; `.env.example` files are the only committed env files).
- `DEMO_MODE` is strictly for local/testing. Do not enable in production.
- Use strong, unique database credentials.
- Missing API key without `DEMO_MODE=True` fails closed with `railradar_not_configured`.