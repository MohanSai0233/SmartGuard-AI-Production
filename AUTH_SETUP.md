# SmartGuard-AI authentication

## Local setup

Create each operator account from the repository root. There is no public
registration endpoint:

```powershell
.\.venv\Scripts\Activate.ps1
python create_user.py operator@example.com
```

The CLI prompts for a password and confirmation. Passwords must be at least
12 characters. Start the backend from the repository root:

```powershell
python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000 --reload
```

In another terminal, run the React frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). Do not use Live Server
for the React application. Vite proxies `/api` and `/outputs` to the backend.

The backend stores accounts, hashed sessions, and alerts in
`data/smartguard.db` by default. `SMARTGUARD_DB_PATH` can point both the API and
account CLI at a different database. The example environment values are in
`.env.example`; Python does not load that file automatically, so configure
environment variables in the shell or deployment platform.

## Deployment notes

The session cookie is HttpOnly and becomes Secure when
`SMARTGUARD_ENV=production`. Production startup requires HTTPS origins in
`FRONTEND_ORIGINS`. Keep the frontend and API on the same site and use a
same-origin reverse proxy where possible. If deploying them on different
sites, configure `SMARTGUARD_COOKIE_SAMESITE=none`,
`SMARTGUARD_COOKIE_SECURE=true`, and `SMARTGUARD_COOKIE_DOMAIN` as appropriate;
cross-site cookie restrictions may still block browser sessions.

This implementation is suitable for local development and a single backend
instance with persistent disk. It is not a complete cloud deployment: SQLite
and local upload/output folders are not shared across instances or suitable
for ephemeral/serverless storage. Before scaling out, migrate accounts,
sessions, and alerts to a managed database; move uploaded and processed videos
to private object storage; and use a shared rate limiter for sign-in attempts.
Do not expose the database or video directories publicly, and do not commit
production secrets.
