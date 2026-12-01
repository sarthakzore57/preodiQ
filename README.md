# Intelligent College Timetable Generator & Management System

A full-stack, production-quality College Department Timetable Generator & Management System built with **React + Vite + Tailwind CSS**, **FastAPI + Pydantic**, **MongoDB**, **Google OR-Tools CP-SAT**, **ReportLab (PDF)**, and **openpyxl (Excel)**.

The scheduling engine models **all academic years, divisions, practical batches, teachers, classrooms, laboratories, shifts, joint-teaching sessions, and synchronized electives** simultaneously as a single global constraint-optimization problem, followed by an independent timetable validator.

---

## Tech Stack

- **Frontend**: React 18, Vite, Tailwind CSS, React Router, Axios, Lucide React, Recharts
- **Backend**: Python, FastAPI, Pydantic v2, PyJWT, bcrypt, Motor / PyMongo
- **Optimization Engine**: Google OR-Tools CP-SAT (`ortools`)
- **Database**: MongoDB (`college_timetable`)
- **Exports**: ReportLab (PDF), openpyxl (Excel)
- **Automated Tests**: Pytest + FastAPI TestClient, Vitest + React Testing Library, Playwright (E2E)

---

## Project Structure

```text
e:\project\timetable\
├── .env.example
├── .env
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                  # FastAPI app + CORS + DB lifespan
│   │   ├── config.py                # Pydantic settings from .env
│   │   ├── database.py              # MongoDB client & unique indexes
│   │   ├── auth.py                  # JWT + bcrypt authentication
│   │   ├── models/                  # Pydantic validation schemas
│   │   ├── routers/                 # REST API endpoints
│   │   ├── engine/
│   │   │   ├── time_utils.py        # Multi-shift interval & slot utilities
│   │   │   ├── feasibility.py       # Pre-generation diagnostics & conflict report
│   │   │   ├── solver.py            # Global OR-Tools CP-SAT optimization engine
│   │   │   ├── validator.py         # Independent timetable conflict validator
│   │   │   └── context.py           # MongoDB scheduling context loader
│   │   └── seed/
│   │       └── demo_data.py         # Idempotent AI & DS demo seeder + generator
│   └── tests/                       # Pytest database, solver, API & export tests
├── frontend/
│   ├── package.json
│   └── src/
│       ├── api/client.js            # Axios client with JWT interceptor
│       ├── context/AuthContext.jsx
│       ├── components/              # Layout, TimetableGrid, Modal, Toast, ConfirmDialog
│       ├── pages/                   # All 16 admin modules + Login
│       └── tests/                   # Vitest + React Testing Library tests
└── e2e/                             # Playwright end-to-end tests
```

---

## Setup & Startup Instructions

### 1. Environment Variables

Copy `.env.example` to `.env` in the repository root and update secrets if deploying to production:

```bash
cp .env.example .env
```

### 2. Database Setup (MongoDB)

Ensure a MongoDB instance is running on `mongodb://localhost:27017` (or set `MONGODB_URI` in `.env` to your MongoDB Atlas / local URI).

If running a local portable MongoDB on Windows:

```powershell
"C:\mongodb\mongodb-win32-x86_64-windows-8.0.4\bin\mongod.exe" --dbpath "C:\mongodb\data" --bind_ip 127.0.0.1 --port 27017
```

### 3. Backend Setup & Demo Seeding

```powershell
pip install -r backend/requirements.txt

# Seed the AI & DS Department demo dataset (4 years, 10 divisions, 20 teachers,
# 26 subjects, 7 classrooms, 7 labs, 2 shifts, 2 synchronized electives) and
# generate the validated department-wide demo timetable:
python -m backend.app.seed.demo_data

# Start the FastAPI server:
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 4. Frontend Setup & Startup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173` in your browser.

---

## Demo Administrator Credentials

- **Email**: `admin@aids.college.edu`
- **Password**: `Admin@123`

*(Configured via `DEMO_ADMIN_EMAIL` and `DEMO_ADMIN_PASSWORD` in `.env`.)*

---

## Running the Automated Test Suite

### Backend Tests (Pytest)

```powershell
python -m pytest backend/tests -v
```

### Frontend Tests (Vitest + React Testing Library)

```powershell
cd frontend
npm test
```

### End-to-End Tests (Playwright)

Ensure MongoDB, the FastAPI backend (`http://127.0.0.1:8000`), and the Vite frontend (`http://127.0.0.1:5173`) are running, then execute:

```powershell
cd e2e
npm install
npx playwright install chromium
npx playwright test
```

---

## Deploying to Render (Backend) & Vercel (Frontend)

### 1. Database (MongoDB Atlas)
Create a free MongoDB Atlas cluster and copy your connection string (`mongodb+srv://...`).

### 2. Backend on Render
- Connect this repository to **Render** as a **Web Service** (or use `render.yaml` Blueprint):
  - **Build Command**: `pip install -r backend/requirements.txt`
  - **Start Command**: `PYTHONPATH=. python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
  - **Environment Variables**:
    - `MONGODB_URI` = your MongoDB Atlas URI
    - `MONGODB_DB_NAME` = `college_timetable`
    - `SECRET_KEY` = strong random secret
    - `CORS_ORIGINS` = `https://<your-vercel-app>.vercel.app`
    - `DEMO_ADMIN_EMAIL` = `admin@aids.college.edu`
    - `DEMO_ADMIN_PASSWORD` = `Admin@123`

### 3. Frontend on Vercel
- Import this repository in **Vercel**:
  - **Root Directory**: `frontend`
  - **Framework Preset**: `Vite`
  - **Build Command**: `npm run build`
  - **Output Directory**: `dist`
  - **Environment Variable**:
    - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api`
- `frontend/vercel.json` is included so React Router paths refresh cleanly without 404 errors.

---

## Known Limitations

- The default solver time limit is 30 seconds (`DEFAULT_SOLVER_TIME_LIMIT_SECONDS=30`); for very dense or heavily constrained custom departments, CP-SAT may return a validated `FEASIBLE` solution rather than proving global optimality within 30 seconds (the solver status badge explicitly distinguishes `OPTIMAL` vs `FEASIBLE`, and the time limit is configurable in the Timetable Configuration Wizard).
- Drag-and-drop editing moves a session within the displayed shift's grid; moving a session to a different room, teacher, or cross-shift slot can be done via the session edit modal on click.
