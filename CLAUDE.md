# CLAUDE.md

## Project Overview
Train Delay Certificate Platform (DelayProof) is a hackathon project to generate verifiable certificates for passengers affected by train delays. It integrates a React frontend, Python (FastAPI) backend, PostgreSQL database, and RailRadar REST API.

## Architecture
React Frontend -> Python FastAPI Backend -> PostgreSQL -> RailRadar REST API.

## Technologies
- **Frontend:** React, Vite, Tailwind CSS, Lucide React.
- **Backend:** Python, FastAPI, SQLAlchemy, PostgreSQL, ReportLab (PDF), qrcode (QR).
- **External Data:** RailRadar REST API (for train status).

## Key Components
- **Backend API (`/backend/backend/app/`):**
  - `routes/`: API endpoints (`/api/check-delay`, `/api/certificates`, `/api/verify`).
  - `services/`: Business logic (`delay_service`, `certificate_service`, `pdf_service`, `qr_service`).
  - `models.py`: SQLAlchemy models (`DelayRecord`, `DelayCertificate`).
- **Frontend App (`/frontend/app/`):**
  - React application with components for Dashboard, Certificate Generation, My Certificates, and Verification.

## RailRadar Integration
- Used strictly for fetching live train running status, using only confirmed "observed" timing data.
- Auth: `Authorization: Bearer <API_KEY>` header.
- Mandatory eligibility rule: delay of 10+ minutes only if arrival timings are explicitly verified via the API.

## Implementation Tasks
### Completed
- Project directory structure setup.
- Initial backend API development (FastAPI).
- Initial frontend application setup (React+Vite).
- Basic database schema (PostgreSQL).
- Certificate generation logic (PDF + QR code).
- Public verification functionality.
- Backend list endpoint (`GET /api/certificates`) with a frontend-safe list response and computed PDF URL.
- RailRadar API client implementation with strict provenance verification.
- Backend verification logic (`check_delay_status`) with structured JSON audit metadata in `DelayRecord.reason`.
- Certificate eligibility enforced at the service boundary: only RailRadar-verified delays of at least 10 minutes can receive a certificate.
- Frontend integration of `/api/check-delay`, `/api/certificates`, and `/api/verify` endpoints.
- Frontend certificate listing supports loading, error/retry, empty, and filtered-empty states using live backend records only.
- Station selection displays readable station names but submits documented RailRadar station codes; no undocumented station lookup endpoint is used.
- Dashboard metrics are derived solely from retrieved certificate records; no seed certificate data or fabricated operational totals remain.
- Backend testing with mocked RailRadar scenarios, certificate/PDF/QR tests, and an observed-data end-to-end flow.

### Phase 2 Verification (2026-11-09 - Post-Cleanup)
- Backend test suite: `38 passed`.
- Frontend production bundle: `npm run build` completed successfully.
- Frontend lint: completed.
- Security cleanup: removed hardcoded credentials, updated `.gitignore`, configured `DEMO_MODE` for safe testing.

### Phase 3 Environment & Security Audit (2026-11-09)
- Backend test suite: `41 passed` (including new `test_demo_security.py` verifying strict demo vs real certificate separation, configuration checks, and fail-closed error handling).
- Frontend production bundle (`npm run build`) and lint (`npm run lint`) completed successfully.
- Security audit verified: demo certificates are distinctly classified as `demo_verified` in database, API responses, PDF output, and verification endpoints; missing API keys without `DEMO_MODE=True` fail closed with `railradar_not_configured`; Docker Compose uses environment variables without hardcoded secrets.
- Project is fully prepared and ready for deployment configuration.

### Pending
- Final deployment configuration and execution (Phase 3).

## Known Future Requirements — Production
- **Production CORS Allowlist:** Restrict `allow_origins` in `app/main.py` from wildcard `["*"]` to explicitly configured production frontend domains (e.g., via `ALLOWED_ORIGINS` environment variable).
- **Object Storage (S3):** Migrate generated PDF certificate storage (`generated_certificates/`) from the local filesystem to S3 or equivalent cloud object storage for horizontal scaling and durability.
- **HTTPS Termination:** Deploy an HTTPS reverse proxy (such as Nginx + Let's Encrypt) in front of the FastAPI backend.
- **Managed Database:** Use a managed PostgreSQL service with connection pooling and secure SSL connections.
- **Secret Management:** Utilize secure secret management (e.g., AWS Secrets Manager, Vault, or environment injection) instead of raw `.env` files in production environments.
