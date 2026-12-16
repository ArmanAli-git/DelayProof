# Train Delay Certification Platform (DelayProof)

Train Delay Certificate Platform (DelayProof) is a project to generate verifiable certificates for passengers affected by train delays, integrating live RailRadar timing data with secure, auditable PDF generation.

## 1. Local Development Setup
1. **Backend:**
   - Navigate to `backend/backend/`.
   - Copy `.env.example` to `.env` and configure `POSTGRES_*` settings and `RAILRADAR_API_KEY`.
   - Start services: `docker-compose up`.
2. **Frontend:**
   - Navigate to `frontend/app/`.
   - Install: `npm install`.
   - Start: `npm run dev`.

## 2. Demo Mode Setup
- To run without a RailRadar API key:
  - Set `DEMO_MODE=True` in `backend/backend/.env`.
  - Restart the backend container: `docker-compose restart`.
- Demo certificates are explicitly labelled "DEMO / MOCK VERIFIED" in PDFs and system logs and are distinguished from real railway-verified records.

## 3. Production Deployment Requirements
- **HTTPS:** Reverse proxy (e.g., Nginx) required for SSL termination.
- **CORS:** Update `app/main.py` to allow only authorized production domains.
- **Storage:** Migrate `generated_certificates/` from local disk to S3/Cloud Storage.
- **Database:** Use a managed PostgreSQL service with SSL/TLS.
- **Secrets:** Use secure environment injection or vault management.

## 4. Environment Variables
| Variable | Purpose | Required |
| :--- | :--- | :--- |
| `POSTGRES_USER` | DB Username | Yes |
| `POSTGRES_PASSWORD` | DB Password | Yes |
| `POSTGRES_DB` | DB Name | Yes |
| `RAILRADAR_API_KEY` | API Auth Token | Yes (if `DEMO_MODE=False`) |
| `DEMO_MODE` | Mocking mode | Optional (Default: `False`) |
| `VITE_API_BASE_URL` | Frontend API URL | Yes |

## 5. Security Considerations
- Never commit `.env` files to Git.
- `DEMO_MODE` is strictly for local/testing. Do not enable in production.
- Use strong, unique database credentials.
