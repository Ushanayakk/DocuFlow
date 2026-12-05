# DocuFlow backend

## Setup (PowerShell)
1. Create PostgreSQL database `docuflow_db`.
2. Copy `.env.example` to `.env` and enter your local PostgreSQL credentials and a generated JWT secret.
3. From this folder:
   `python -m venv venv`
   `venv\Scripts\Activate.ps1`
   `python -m pip install -r requirements.txt`
4. Create the initial administrator:
   `python create_admin.py`
5. Start API:
   `python -m uvicorn app.main:app --reload`
6. Swagger: http://127.0.0.1:8000/docs

The app creates missing tables at startup. `create_all` does not migrate an existing schema. If your earlier tables have different columns/types, back up the database and reconcile the schema before using this package. Do not drop existing tables blindly.

## Security / scope
- Never commit `.env`, uploads, real office documents, or credentials.
- Use synthetic test files until office use is approved.
- READ prevents application download; it cannot prevent screenshots or external capture.
- Initial preview supports PDF/TXT. DOCX/XLSX are downloadable for WRITE users. Full in-app Office editing is not included in this MVP.
- Use HTTPS, secure token storage, rate limiting, audit review, backups, malware scanning and migrations before production use.
