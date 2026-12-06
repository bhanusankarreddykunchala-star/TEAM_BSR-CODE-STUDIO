# Live Deployment Guide — Vercel (Frontend) + Render (Backend & PostgreSQL)

## Database Strategy for Production
- **Why not SQLite in production?** Cloud web services like Render use ephemeral container filesystems that reset on every redeploy or restart.
- **Production Database**: `render.yaml` provisions a managed **PostgreSQL** database (`team-bsr-code-studio-db`) and injects `DATABASE_URL`. The backend automatically normalizes `postgres://` and `postgresql://` URLs to `postgresql+psycopg://` for SQLAlchemy 2.x (`psycopg[binary]`).

---

## Step 1: Deploy Backend + PostgreSQL on Render
1. Push your latest commit to GitHub (`https://github.com/bhanusankarreddykunchala-star/TEAM_BSR-CODE-STUDIO`).
2. Log in to [Render](https://render.com) and click **New → Blueprint**.
3. Connect the `TEAM_BSR-CODE-STUDIO` repository — Render detects `render.yaml` at the root and prepares:
   - **Web Service**: `team-bsr-code-studio-api` (`rootDir: backend`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/v1/health`)
   - **PostgreSQL**: `team-bsr-code-studio-db`
4. Set secret environment variable in the Render dashboard (optional for Gemini Live Mode; omit to run Demo Mode):
   - `GEMINI_API_KEY`: `<your-gemini-api-key>`
   - `CORS_ORIGINS`: Add your exact Vercel URL once deployed (e.g., `https://team-bsr-code-studio.vercel.app`)
5. Deploy and verify `https://<your-render-service>.onrender.com/api/v1/health` returns `{"status": "healthy", "database_dialect": "postgresql"}`.

---

## Step 2: Deploy Frontend on Vercel
1. Log in to [Vercel](https://vercel.com) and click **Add New → Project**.
2. Import `TEAM_BSR-CODE-STUDIO`.
3. Set **Root Directory** to `frontend`.
4. Confirm build settings (auto-detected via Vite + `frontend/vercel.json` SPA rewrites):
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
5. Add Environment Variable:
   - `VITE_API_BASE_URL`: `https://<your-render-service>.onrender.com/api/v1`
6. Click **Deploy**.

---

## Required Environment Variables Summary

| Service | Variable | Required | Example / Default |
| :--- | :--- | :--- | :--- |
| Backend (Render) | `DATABASE_URL` | Yes (auto via Blueprint) | `postgresql://...` |
| Backend (Render) | `APP_ENV` | Yes | `production` |
| Backend (Render) | `AI_PROVIDER` | No | `auto` (`auto` \| `gemini` \| `demo`) |
| Backend (Render) | `GEMINI_API_KEY` | Optional (for Live AI) | Server-side secret only |
| Backend (Render) | `GEMINI_MODEL` | No | `gemini-2.5-flash` |
| Backend (Render) | `SANDBOX_MODE` | No | `subprocess` |
| Backend (Render) | `CORS_ORIGINS` | Yes | `https://your-app.vercel.app` |
| Backend (Render) | `CORS_ORIGIN_REGEX` | No | `https://.*\.vercel\.app` |
| Frontend (Vercel) | `VITE_API_BASE_URL` | Yes | `https://your-api.onrender.com/api/v1` |
