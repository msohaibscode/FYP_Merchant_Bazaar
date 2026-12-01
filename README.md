# Merchant Bazaar

Multi-tenant B2B2C e-commerce SaaS platform with an integrated real-time AI Voice Salesman, built with **FastAPI**, **PostgreSQL**, and **Next.js**.

---

## Tech Stack

- **Backend:** FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, Uvicorn (`backend/`)
- **Database:** PostgreSQL (e.g. Neon Serverless / local PostgreSQL)
- **Authentication:** JWT (`python-jose` + `passlib[bcrypt]`) with role-based access (Admin, Seller)
- **Media Storage:** Cloudinary
- **AI Voice Salesman:** Groq API + streaming WebSocket gateway (`/ws/assistant/{store_slug}`), VAD, STT, and Edge Neural TTS
- **Frontend:** Next.js 16 (App Router), React 19, TypeScript (`frontend/`)

---

## Project Structure

```text
.
├── audit/              # System audits & phase test reports
├── backend/            # FastAPI backend, Alembic migrations, services & tests
│   ├── alembic/        # Database migration scripts
│   ├── app/            # Routers, models, schemas, services, dependencies
│   ├── .env.example    # Backend environment variable template
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── requirements.txt
├── frontend/           # Next.js 16 App Router frontend
│   ├── public/         # Static assets
│   ├── src/            # Pages, components, hooks, context, services
│   ├── .env.example    # Frontend environment variable template
│   └── package.json
├── context.md          # Architecture & development log
└── run-backend.bat     # Windows helper script to start FastAPI on port 8000
```

---

## Local Setup

### 1. Backend (`backend/`)

1. Create and activate a Python virtual environment, then install dependencies:
   ```bash
   cd backend
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate

   pip install -r requirements.txt
   ```
2. Create `backend/.env` from `backend/.env.example` and configure your credentials (`DATABASE_URL`, `SECRET_KEY`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `CLOUDINARY_*`, `GROQ_API_KEY`).
3. Run database migrations:
   ```bash
   alembic upgrade head
   ```
4. Start the backend server (port `8000`):
   ```bash
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   *(On Windows, `run-backend.bat` launches Uvicorn using `..\venv\Scripts\python.exe`.)*

API docs are available at `http://localhost:8000/api/docs` and health check at `http://localhost:8000/api/health`.

### 2. Frontend (`frontend/`)

1. Install dependencies:
   ```bash
   cd frontend
   npm install
   ```
2. Create `frontend/.env.local` from `frontend/.env.example`:
   ```env
   NEXT_PUBLIC_API_URL=http://localhost:8000/api
   NEXT_PUBLIC_BASE_DOMAIN=localhost:3000
   ```
3. Start the development server:
   ```bash
   npm run dev
   ```

The app runs at `http://localhost:3000`.

---

## Docker (Backend)

```bash
cd backend
docker compose up --build
```
