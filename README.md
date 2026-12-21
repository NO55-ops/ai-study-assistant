# AI Study Assistant

A full-stack AI-powered study assistant that transforms learning material (PDFs, DOCX, PPTX, TXT) into personalized summaries, quizzes, flashcards, AI tutoring, and study plans. Built for high school, IB, AP, and SAT students.

## Tech Stack

- **Frontend**: React 19, React Router, Tailwind CSS, shadcn/ui, Lucide Icons, Sonner
- **Backend**: FastAPI (Python), Motor (async MongoDB driver), OpenAI SDK
- **Database**: MongoDB
- **Auth**: JWT (HTTP-only cookies) with bcrypt password hashing
- **Storage**: Local filesystem (configurable via `STORAGE_DIR`)
- **UI Design**: Neo-Brutalist Soft (pastel palette + hard shadows + solid borders)

## Project Structure

```
.
├── backend/
│   ├── server.py            # FastAPI app, all API routes, models, LLM helpers
│   ├── requirements.txt     # Python dependencies
│   ├── .env.example         # Backend env template
│   └── storage/             # (auto-created) Local file uploads
│
├── frontend/
│   ├── src/
│   │   ├── App.js           # Router + global providers
│   │   ├── index.css        # CSS variables (theming, dark mode)
│   │   ├── components/      # NotesWidget, Navbar, ProtectedRoute
│   │   ├── context/         # AuthContext, ThemeContext
│   │   ├── pages/           # Login, Dashboard, Upload, Documents, Tutor, Quiz, Flashcards, Settings, Notes
│   │   └── services/api.js  # Axios client + typed service methods
│   ├── package.json
│   └── .env.example         # Frontend env template
│
└── README.md
```

## Prerequisites

- **Node.js** ≥ 18 and **Yarn**
- **Python** ≥ 3.10
- **MongoDB** ≥ 6 (local install or MongoDB Atlas cloud)
- An **OpenAI API key** (required for AI features — summary, tutor, quiz, flashcards, study plan)

## Setup — Backend

```bash
cd backend

# 1. Create a virtual environment
python3 -m venv venv
source venv/bin/activate            # macOS/Linux
# venv\Scripts\activate             # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env — set MONGO_URL, DB_NAME, JWT_SECRET, OPENAI_API_KEY

# 4. Run the API server
uvicorn server:app --reload --host 0.0.0.0 --port 8001
```

The API is now live at `http://localhost:8001` (Swagger docs at `http://localhost:8001/docs`).

An **admin user is auto-seeded** on startup using `ADMIN_EMAIL` / `ADMIN_PASSWORD` from `.env` (defaults: `admin@studyai.com` / `admin123`).

## Setup — Frontend

```bash
cd frontend

# 1. Install dependencies
yarn install

# 2. Configure environment
cp .env.example .env
# Edit .env — set REACT_APP_BACKEND_URL (e.g. http://localhost:8001)

# 3. Run the dev server
yarn start
```

The app is now live at `http://localhost:3000`.

### Before pushing

Run the same production build Vercel runs. It fails on any ESLint warning, including
`react-hooks/exhaustive-deps`, so deployment failures are caught before you push:

```bash
cd frontend
npm run verify:build
```

The same check runs in CI on every push and pull request (`.github/workflows/frontend-build.yml`).

## Setup — MongoDB

### Option A: Local MongoDB
```bash
# macOS (Homebrew)
brew tap mongodb/brew
brew install mongodb-community
brew services start mongodb-community

# Ubuntu / Debian
sudo apt-get install -y mongodb
sudo systemctl start mongod

# Docker (any OS)
docker run -d --name mongo -p 27017:27017 mongo:7
```
Then set `MONGO_URL=mongodb://localhost:27017` in `backend/.env`.

### Option B: MongoDB Atlas (cloud)
1. Create a free cluster at [mongodb.com/atlas](https://www.mongodb.com/atlas).
2. Copy the SRV connection string.
3. Set `MONGO_URL=mongodb+srv://<user>:<pass>@<cluster>.mongodb.net/?retryWrites=true` in `backend/.env`.

## Environment Variables

### `backend/.env`
| Variable | Required | Default | Description |
|---|---|---|---|
| `MONGO_URL` | yes | `mongodb://localhost:27017` | MongoDB connection string |
| `DB_NAME` | yes | `studyai` | Database name |
| `JWT_SECRET` | yes | — | Long random secret for signing JWT tokens |
| `OPENAI_API_KEY` | recommended | — | Required for AI features. Get one at [platform.openai.com](https://platform.openai.com/api-keys) |
| `OPENAI_MODEL` | no | `gpt-4o-mini` | Model used by all AI endpoints |
| `AI_MODEL` | no | falls back to `OPENAI_MODEL` | Preferred model id; use this when switching providers |
| `AI_REQUEST_TIMEOUT_SECONDS` | no | `60` | Per-request timeout (5–300 seconds) |
| `AI_MAX_RETRIES` | no | `2` | Retries for timeouts, 429 and 5xx responses (0–5) |
| `AI_RETRY_BACKOFF_SECONDS` | no | `0.6` | Base delay between retries, doubled each attempt |
| `AI_FALLBACK_MODEL` | no | — | Second model on the same account, tried after the primary fails |
| `AI_FALLBACK_BASE_URL`, `AI_FALLBACK_API_KEY`, `AI_FALLBACK_MODEL` | no | — | A separate fallback provider; all three are required |
| `STORAGE_DIR` | no | `./storage` | Absolute or relative path for uploaded file storage |
| `CORS_ORIGINS` | no | `*` | Comma-separated list of allowed origins |
| `ADMIN_EMAIL` | no | `admin@studyai.com` | Email of the auto-seeded admin |
| `ADMIN_PASSWORD` | no | `admin123` | Password of the auto-seeded admin |
| `RESEND_API_KEY` | yes (password reset) | — | Resend API key used to send password reset emails. Get one at [resend.com/api-keys](https://resend.com/api-keys). Never commit it. |
| `PASSWORD_RESET_FROM` | yes (password reset) | — | Verified sender for reset emails, e.g. `AI Study Assistant <no-reply@yourdomain.com>` |
| `FRONTEND_URL` | yes (password reset) | `https://ai-study-assistant-beryl-alpha.vercel.app` | Public frontend origin used to build the reset link |

### `frontend/.env`
| Variable | Required | Description |
|---|---|---|
| `REACT_APP_BACKEND_URL` | yes | Full URL to backend API (e.g. `http://localhost:8001`) |

## Building for Production

### Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn server:app --host 0.0.0.0 --port 8001 --workers 4
```
Use a process manager like **systemd**, **supervisor**, or **PM2** for auto-restart. Put **nginx** or **Caddy** in front for HTTPS.

### Frontend
```bash
cd frontend
yarn build
# Serves optimized static files from ./build
# Deploy to Vercel, Netlify, or any static host, OR serve via nginx:
#   root /path/to/frontend/build;
#   try_files $uri /index.html;
```

Make sure the frontend's `REACT_APP_BACKEND_URL` (baked in at build time) points to your deployed API domain.

## API Endpoints

All backend routes are prefixed with `/api`.

### Auth
- `POST /api/auth/register` — Create account
- `POST /api/auth/login` — Log in (sets HTTP-only cookie)
- `POST /api/auth/logout` — Clear session
- `GET /api/auth/me` — Get current user
- `POST /api/auth/onboarding` — Save curriculum/subjects/goals
- `POST /api/auth/forgot-password` — Email a single-use reset link (generic response, 30-minute expiry)
- `POST /api/auth/reset-password` — Consume a reset token and set a new password (8–72 characters)

### Documents
- `POST /api/documents/upload` — Upload PDF/DOCX/PPTX/TXT (`multipart/form-data`)
- `GET /api/documents` — List user's documents
- `GET /api/documents/{id}` — Fetch document metadata
- `DELETE /api/documents/{id}` — Soft-delete

### AI
- `POST /api/ai/summary` — Generate summary (types: `short`, `detailed`, `bullet_points`, `timeline`)
- `POST /api/ai/tutor` — Streamed SSE tutor chat
- `POST /api/ai/quiz` — Generate quiz JSON
- `POST /api/ai/flashcards` — Generate flashcards JSON
- `POST /api/ai/study-plan` — Generate weekly study plan (draft; sessions are created on approval)
- `POST /api/ai/concept-map` — Build a validated concept map from one document

### Planner, concept maps and study workspace
- `GET /api/planner/plan` — Latest plan, its sessions and calendar counts
- `POST /api/planner/plans/{id}/approve` — Create calendar sessions from a draft plan (safe to repeat)
- `GET /api/planner/calendar?start=&end=` — Sessions in a date window
- `POST/PUT/DELETE /api/planner/sessions...` — Add, edit, complete or delete one session
- `POST /api/planner/reschedule/preview` and `/apply` — Move missed sessions after review
- `GET /api/concept-maps` — List maps (summaries only)
- `GET /api/concept-maps/{id}` — Full map with nodes, typed edges and evidence
- `POST /api/concept-maps/{id}/sections/{key}/regenerate` — Replace one section only
- `DELETE /api/concept-maps/{id}` — Delete a map

The planner pages need migration `20261212_006_study_plan_sessions.sql`.
Concept maps need migration `20261213_007_concept_maps.sql`.
Revision-session reuse needs migration `20261214_008_revision_session_dedupe.sql`.
The shared revision-topic identity and final unique index need
`20261215_009_revision_topic_identity.sql`.
Mock exams (timed attempts, flags, autosave, history) and named flashcard sets with study progress need
`20261216_010_mock_exams_and_flashcards.sql`.

### Hosted Supabase compatibility (TEXT identifiers)

The hosted project uses TEXT `users.id` and `documents.id`. Run
`20261217_000_hosted_baseline.sql` first: it verifies the 13 existing hosted legacy tables
and their key/owner columns (it aborts if one is missing and never invents a legacy table
definition), then creates only the 10 missing repository-owned tables, mirroring the real
TEXT/UUID key types without changing existing tables or rows. Then run migrations 004,
001, 002, 003, 005, 006, 007, 008, 009 and 010 in order, followed by `supabase_rls.sql` and
the final PostgREST schema reload. RLS policies compare `auth.uid()::text` with
`<owner>::text`, so they work with both TEXT and UUID owner columns.

Phase 2 study features include the **Tests** section (`/tests`: Quizzes, Mock Exams, Previous attempts,
Results & performance), retryable quizzes with saved drafts, flashcard set management, and the original
practice **Question bank** (`/question-bank`, also linked from Library). Questions are original
AI-generated practice material, not official examination-board or past-paper questions.
Run all migrations before `supabase_rls.sql`, then reload the PostgREST schema cache.

### Notes
- `GET /api/notes` — List
- `POST /api/notes` — Create
- `PUT /api/notes/{id}` — Update
- `DELETE /api/notes/{id}` — Delete

### Progress & Dashboard
- `GET /api/progress/stats`
- `POST /api/progress/log-activity`
- `GET /api/dashboard`
- `GET /api/study-plan/current`
- `GET /api/flashcards`

## Concept maps and the study workspace

A concept map is generated from one document and stored per user. Every node is
marked as `document` (with a short quoted excerpt as evidence) or `ai` (an added
explanation). Edges must use a specific relation; generic links, self-loops,
duplicate nodes and dangling edges are rejected by `backend/concept_maps.py`
before anything is stored.

Each map response includes `document_status` (`linked`, `deleted`, `detached`,
or `missing`) and `evidence_verified`. If the source document is soft-deleted or
detached, the map and its old quotations stay readable for reference, but they
are clearly marked as unverified and regeneration is disabled. Restoring a
soft-deleted document (`is_deleted = false`) makes the map linked and verified
again because the document text was not changed.

The `/concept-maps` page lists maps, opens the graph, regenerates a single
section and deletes a map. The renderer is a custom SVG canvas with pan, zoom,
collapsing branches and a source panel, so no calendar/graph library is needed.

`/documents/{id}/revise` keeps one document open while you switch between the
summary, concept map, flashcards, quiz, tutor and revision tabs. The selected
document id and topic carry over to the quiz, tutor and revision pages.

## Troubleshooting

| Problem | Fix |
|---|---|
| `ImportError: No module named 'X'` | `pip install -r requirements.txt` (in the venv) |
| `MongoDB connection error` | Verify `MONGO_URL` and that MongoDB is running (`mongo --eval "db.stats()"`) |
| `AI endpoint returns 503` | `OPENAI_API_KEY` missing in `backend/.env` — add it and restart |
| `CORS error in browser` | Set `CORS_ORIGINS=http://localhost:3000` in `backend/.env` |
| Login works but subsequent requests fail | Ensure frontend calls use `withCredentials: true` (already set) and backend cookie domain matches |
| Upload fails silently | Check `backend/storage/` exists and is writable |
| Reset email never arrives | Verify `RESEND_API_KEY` and `PASSWORD_RESET_FROM`, and that the sender's domain is verified in Resend. Sending to arbitrary recipients requires a verified domain |
| Reset link reports as invalid | Links expire after 30 minutes and can only be used once — request a new one from `/forgot-password` |

## License

MIT — do whatever you want.
