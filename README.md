# Alumni Tracking System

This project is an **Alumni Tracking System** developed for the Web Programming course at Istanbul University.

> **🌐 Live Demo (Render + Neon PostgreSQL):** [https://alumni-tracking-brm7.onrender.com/](https://alumni-tracking-brm7.onrender.com/) · [Swagger UI (`/api/swagger`)](https://alumni-tracking-brm7.onrender.com/api/swagger) · [Health Check (`/health`)](https://alumni-tracking-brm7.onrender.com/health)
>
> **Documentation:** [Data Design (`ddd.md`)](ddd.md) · [Brand Guidelines (`brand.md`)](brand.md) · [Design System (`design.md`)](design.md)

## Technology Stack

* **Backend:** FastAPI (Python)
* **API Documentation:** Swagger UI & OpenAPI (Automated)
* **Database:** PostgreSQL 16
* **ORM & Migrations:** SQLAlchemy & Alembic
* **Templating (View):** Jinja2 HTML Templates
* **Containerization:** Docker & Docker Compose

## MVC + Middleware & Service Architecture

The application adopts the **Model-View-Controller (MVC)** architectural design pattern combined with a **Guardian & Logger Middleware** pipeline and a **Service Layer** for external (**Out Services**) integrations such as **Mailing (Mailtrap.io)** to ensure separation of concerns, observability, error resilience, and maintainability:

```mermaid
flowchart TD
    Client(["Client (Browser / Postman / Swagger UI)"])

    subgraph MiddlewareLayer ["Middleware Layer (middlewares/)"]
        Logger["LoggerMiddleware<br/>• Terminal request log: HH:MM:SS METHOD /route status ms"]
        Guardian5xx["ServerErrorGuardianMiddleware (5xx)<br/>• Catches 500–599 & unhandled exceptions<br/>• Logs traceback to logs/error.logs"]
        Guardian404["NotFoundGuardianMiddleware (404)<br/>• Catches 404 with reason<br/>• Redirects invalid web requests to /404"]
    end

    subgraph ControllerLayer ["Controller Layer (controllers/)"]
        Router["Controllers & Routers<br/>• UserController & ApiUserController<br/>• AnnouncementController & ApiAnnouncementController<br/>• JobController & ApiJobPostingController<br/>• ApiApplicationController"]
    end

    subgraph ServiceLayer ["Service Layer (services/)"]
        MailService["MailService<br/>• Email composition & template rendering<br/>• Decouples internal layers from external mailers"]
        AIService["AIService<br/>• Cover letters, job/announcement drafts & Q&A<br/>• Context-aware Alumni AI assistant"]
        AuthService["AuthService (Planned)<br/>• University domain verification & approval queue"]
    end

    subgraph OutServices ["Out Services (External Integrations)"]
        Mailing["Mailing Service (Mailtrap.io SMTP)<br/>• Sandbox email testing & transactional delivery"]
        GeminiAI["AI Service (Google Gemini API)<br/>• Generative AI content & assistant responses"]
    end

    subgraph ModelLayer ["Model Layer (models/ & database/)"]
        Schemas["Pydantic Schemas<br/>• UserCreate / Update / Patch<br/>• AnnouncementCreate / Update / Patch<br/>• JobPostingCreate / Update / Patch<br/>• ApplicationCreate / Update / Patch"]
        Storage["PostgreSQL Database (SQLAlchemy ORM)<br/>• users, announcements, job_postings, applications"]
    end

    subgraph ViewLayer ["View Layer (views/ & templates/)"]
        HTMLViews["Jinja2 Web Pages (HTMLResponse)<br/>• Landing, About, Users, Announcements<br/>• Jobs, Job Detail, Applications<br/>• 404.html & 500.html Guardian Pages"]
        JSONViews["JSON Responses<br/>• REST API DTOs & Guardian Reason Payloads"]
        DocViews["Interactive Docs<br/>• Swagger UI (/api/swagger)"]
    end

    Client -->|"1. HTTP Request"| Logger
    Logger --> Guardian5xx
    Guardian5xx --> Guardian404
    Guardian404 -->|"2. Dispatches route"| Router
    Router -->|"3. Validates & queries"| Schemas
    Schemas -->|"4. ORM operations"| Storage
    Storage -->|"5. Returns state"| Router
    Router <-->|"6. Calls service layer"| ServiceLayer
    ServiceLayer <-->|"7a. Outbound SMTP / API"| Mailing
    ServiceLayer <-->|"7b. Outbound HTTPS REST"| GeminiAI
    Router -->|"8. Renders view"| ViewLayer
    ViewLayer -->|"9. HTTP Response (HTML/JSON)"| Client
```

---

### 1. Model (M) — Data Representation, Validation & CRUD Logic

The **Model** layer encapsulates the data structures, validation rules, SQLAlchemy ORM persistence, and CRUD operations:

* **User Model (`models/user.py`):**
  * Backed by PostgreSQL (`users` table).
  * CRUD functions: `User.create`, `User.get_all`, `User.get_by_id`, `User.get_by_email`, `User.update`, `User.patch`, `User.delete`.
* **Announcement Model (`models/announcement.py`):**
  * Backed by PostgreSQL (`announcements` table).
  * CRUD functions: `Announcement.create`, `Announcement.get_all`, `Announcement.get_by_id`, `Announcement.update`, `Announcement.patch`, `Announcement.delete`.
* **JobPosting Model (`models/job_posting.py`):**
  * Backed by PostgreSQL (`job_postings` table, 1-N relationship with `users` via `posted_by`).
  * **Validation Rules (`JobPostingCreate`, `JobPostingUpdate`, `JobPostingPatch`):**
    * `title`: **Required**, max **120 characters** (`VARCHAR(120)`).
    * `company`: **Required** (`VARCHAR(150)`).
    * `city`: **Optional** (`VARCHAR(150)`, nullable).
    * `description`: **Optional** (`TEXT`, nullable).
    * `application_url`: **Optional** external application link (`VARCHAR(500)`, nullable).
* **Application Model (`models/application.py`):**
  * Backed by PostgreSQL (`applications` table, N-N relationship between `users` and `job_postings`).

### 2. View (V) — Presentation & Serialization

The **View** layer formats and presents data to clients and users:

* **HTML Views (`views/` & `views/templates/`):**
  * `users.html`, `announcements.html`, `announcement_detail.html`, `announcement_edit.html`, `jobs.html`, `job_detail.html`, `applications.html`.
  * `404.html`: Generic 404 Guardian error page matching the application's glassmorphism theme, displaying the error `reason`, `method`, and `path`.
  * `500.html`: 5xx Guardian server error page displaying the `status_code` and `reason`.
* **REST API JSON Views:**
  * Standardized JSON structures serialized from Python dictionaries and Pydantic schemas.
* **Interactive Documentation Views:**
  * **Swagger UI** (`/api/swagger`, `/docs`) and the **OpenAPI Schema** (`/openapi.json`).

### 3. Controller (C) — Request Handling & Application Logic

* **Web (HTML) Controllers:**
  * `UserController` (`/users`)
  * `AnnouncementController` (`/announcements`)
  * `JobController` (`/jobs`, `/applications`)
* **REST API (JSON) Controllers:**
  * `ApiUserController` (`/api/users`)
  * `ApiAnnouncementController` (`/api/announcements`)
  * `ApiJobPostingController` (`/api/job-postings` and `/api/users/{user_id}/job-postings`)
  * `ApiApplicationController` (`/api/applications`, `/api/users/{user_id}/applications`, `/api/job-postings/{job_id}/applications`)

### 4. Service Layer & Out Services (`services/` → Mailing)

To keep internal application layers (`controllers/`, `models/`, `middlewares/`) decoupled from external providers (**Out Services**), outbound integrations are isolated inside the **Service Layer**:

* **Internal Layers ↔ Service Layer (`services/`):** Controllers invoke service functions instead of embedding SMTP or third-party SDK logic directly in route handlers.
* **Service Layer ↔ Out Services (`Mailing`):**
  * **`MailService` (`services/mail_service.py` — planned):** Formats and dispatches transactional emails (registration verification, password reset, application notifications) to an external mailing provider.
  * **External Provider (`Mailtrap.io`):** Used as the development SMTP sandbox so outgoing emails can be safely captured and inspected without sending to real user inboxes.

---

## Authentication & Role-Based Access Control (Auth & RBAC)

The application implements cookie-based session authentication, PBKDF2-HMAC-SHA256 password hashing, middleware route protection, and a 5-role RBAC model (`admin`, `staff`, `academic`, `alumni`, `student`):

### 1. Registration, Login & Logout (`controllers/auth_controller.py`)
* **Gateway Entry (`/` & `/register`):** Opening the site root `/` renders the standalone registration gateway (`register.html`) without the internal system navbar. Passwords are salted and hashed via `PBKDF2-HMAC-SHA256` (`hash_password` in `models/user.py`).
* **Login (`/login`):** Verifies credentials via `User.authenticate(email, password)` (checking `is_active` and `password_hash`), sets an `httponly` `alumni_user_id` cookie, and redirects (`303`) to `/home`.
* **Logout (`/logout`):** Clears the `alumni_user_id` cookie and redirects to `/login`.
* **Future Service Layer (Deferred):** Hybrid university email domain verification (`@ogr.iu.edu.tr` / `@istanbul.edu.tr` auto-activation vs. personal email approval queue) is documented in `ddd.md` and reserved for a future `services/auth_service.py` layer.

### 2. Auth Middleware (`middlewares/auth_middleware.py`)
* Resolves `request.state.current_user` from the `alumni_user_id` cookie on every incoming request.
* **Public paths:** `/`, `/register`, `/login`, `/logout`, `/404`, `/api/health`, `/api/swagger`, `/docs`, `/openapi.json`, `/redoc`, and `/static/*`.
* **Protected paths:** Unauthenticated browser requests redirect (`302`) to `/login`; unauthenticated `/api/*` requests receive `401 Unauthorized` JSON.

### 3. Roles, Dynamic Navigation & User-Specific Pages
The shared navbar (`views/templates/_navbar.html`) dynamically adapts menu items to `request.state.current_user.role`:

| Role | Access Highlights |
| :--- | :--- |
| **`admin`** | Full access including **Admin Panel** (`/admin`), **Users** (`/users`), **Swagger UI**, **My Jobs** (`/my-jobs`), **My Applications** (`/my-applications`), and **Profile** (`/profile`) |
| **`staff`** | Announcements, Jobs, Applications, **My Jobs** (`/my-jobs`), **Swagger UI**, and **Profile** (`/profile`) |
| **`academic`** | Announcements, Jobs, Applications, **My Jobs** (`/my-jobs`), and **Profile** (`/profile`) |
| **`alumni`** | Announcements, Jobs, Applications, **My Jobs** (`/my-jobs`), **My Applications** (`/my-applications`), and **Profile** (`/profile`) |
| **`student`** | Announcements, Jobs, Applications, **My Applications** (`/my-applications`), and **Profile** (`/profile`) *(blocked from `/my-jobs` and `/admin` with `403.html`)* |

* **Admin Panel (`controllers/admin_controller.py` -> `/admin`):** Restricted to `role == 'admin'`. Allows creating users with any role, updating user `role` / `is_active`, toggling/deleting job postings, deleting announcements, and updating/deleting applications.
* **User-Specific Portal (`controllers/portal_controller.py`):**
  * `/profile`: View and update own profile fields (`role` and `is_active` are read-only).
  * `/my-applications`: View and withdraw only the user's own job applications.
  * `/my-jobs`: Create/toggle/delete the user's own job postings and review/update statuses of applications submitted to those postings.

---

## Middleware & Error Logging (`middlewares/` & `logs/error.logs`)

| Middleware / Module | File | Description |
| :--- | :--- | :--- |
| **LoggerMiddleware** | `middlewares/logger_middleware.py` | Logs every incoming HTTP request to the terminal in the format: `HH:MM:SS  METHOD /route status_code duration ms` (e.g. `10:20:30  POST /user 201 18 ms`). Also logs non-404 `4xx` errors to `logs/error.logs`. |
| **NotFoundGuardianMiddleware (404 Guardian)** | `middlewares/not_found_guardian_middleware.py` | Intercepts all `404 Not Found` responses, determines the exact `reason` (undefined route vs. missing database record), logs the error to `logs/error.logs`, redirects invalid web/browser requests (`302 Found`) to the generic `/404` page, and returns JSON with `reason` for `/api/...` requests. |
| **ServerErrorGuardianMiddleware (5xx Guardian)** | `middlewares/server_error_guardian_middleware.py` | Intercepts all `500–599` responses and unhandled runtime exceptions, writes the error reason and stack trace to `logs/error.logs` (instead of cluttering the terminal), and returns `500.html` (for browser requests) or a JSON error payload with `reason` (for `/api/...` requests). |
| **Error Logger** | `middlewares/error_logger.py` | Writes structured error entries and tracebacks to `logs/error.logs`. |

### Testing the Middlewares & Inspecting Logs

1. **Terminal Request Logs (`LoggerMiddleware`):**
   ```powershell
   docker compose logs -f web
   ```
   Example output:
   ```text
   alumni_web  | 06:57:55  GET /jobs 200 129 ms
   alumni_web  | 06:57:55  POST /api/job-postings 201 18 ms
   ```
2. **404 Guardian & Generic `/404` Redirect:**
   * Visit an invalid URL in your browser (e.g. [http://localhost:8000/gecersiz-sayfa](http://localhost:8000/gecersiz-sayfa) or [http://localhost:8000/jobs/999999](http://localhost:8000/jobs/999999)) — it automatically redirects to `/404?path=...&method=...&reason=...` and displays the styled 404 Guardian page.
   * Or test the JSON API: `curl.exe http://localhost:8000/api/users/999999`.
3. **5xx Guardian:**
   * Visit [http://localhost:8000/error-test](http://localhost:8000/error-test) in your browser to see the styled 500 Guardian page, or run `curl.exe http://localhost:8000/api/error-test` for the JSON response.
4. **Error Log File (`logs/error.logs`):**
   ```powershell
   Get-Content logs\error.logs
   ```

---

## Project Modular Directory Structure

```text
Alumni/
├── controllers/                             # Controller layer: HTML & REST API request handling
│   ├── __init__.py
│   ├── user_controller.py                   # /users (HTML CRUD)
│   ├── auth_controller.py                   # /register, /login, /logout
│   ├── admin_controller.py                  # /admin (Admin-only management panel)
│   ├── portal_controller.py                 # /profile, /my-applications, /my-jobs
│   ├── api_user_controller.py               # /api/users (JSON REST API)
│   ├── announcement_controller.py           # /announcements (HTML CRUD)
│   ├── api_announcement_controller.py       # /api/announcements (JSON REST API)
│   ├── job_controller.py                    # /jobs & /applications (HTML CRUD)
│   ├── api_job_posting_controller.py        # /api/job-postings & nested user routes
│   └── api_application_controller.py        # /api/applications & nested routes
├── middlewares/                             # Middleware layer: Auth, Logging & Error Guardians
│   ├── __init__.py
│   ├── auth_middleware.py                   # Cookie session resolution & route protection
│   ├── logger_middleware.py                 # Terminal request logger (time method route status ms)
│   ├── not_found_guardian_middleware.py     # 404 Guardian (reason + redirect to /404)
│   ├── server_error_guardian_middleware.py  # 5xx Guardian (catches 500s & exceptions)
│   └── error_logger.py                      # Writes error details & tracebacks to logs/error.logs
├── models/                                  # Model layer: Pydantic schemas & SQLAlchemy CRUD
│   ├── __init__.py
│   ├── user.py
│   ├── announcement.py
│   ├── job_posting.py
│   └── application.py
├── services/                                # Service layer: External/Out Services integration
│   ├── __init__.py
│   ├── mail_service.py                      # Outbound mailing service (Mailtrap.io SMTP)
│   ├── ai_service.py                        # Outbound AI assistant service (Google Gemini API)
│   └── auth_service.py                      # University email verification & approval workflow (planned)
├── database/                                # Database engine, session, ORM tables, factories & seed
│   ├── __init__.py
│   ├── session.py
│   ├── tables.py
│   ├── factories.py
│   └── seed.py
├── migrations/                              # Alembic schema migrations (0001 to 0006)
│   ├── env.py
│   └── versions/
│       ├── 0001_initial_schema.py
│       ├── 0002_create_job_postings.py
│       ├── 0003_create_applications.py
│       ├── 0004_update_job_postings_rules.py
│       ├── 0005_add_user_password_hash.py
│       └── 0006_add_user_role_and_is_active.py
├── views/                                   # View layer: View classes & Jinja2 HTML templates
│   ├── __init__.py
│   ├── user_view.py
│   ├── announcement_view.py
│   ├── job_view.py
│   └── templates/
│       ├── _navbar.html
│       ├── announcement_base.html
│       ├── users.html
│       ├── announcements.html
│       ├── announcement_detail.html
│       ├── announcement_edit.html
│       ├── jobs.html
│       ├── job_detail.html
│       ├── applications.html
│       ├── register.html
│       ├── login.html
│       ├── admin.html
│       ├── profile.html
│       ├── my_applications.html
│       ├── my_jobs.html
│       ├── 403.html
│       ├── 404.html
│       └── 500.html
├── logs/
│   └── error.logs                           # Persistent error & exception log file
├── ddd.md                                   # Data Design Documentation (ER Diagram & Table Rules)
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── main.py                                  # Application entrypoint, middleware & router registration
└── README.md
```

---

## Data Design ([ddd.md](ddd.md))

The relational database schema and validation rules are documented in **[ddd.md](ddd.md)** (Data Design Documentation):

| Table | Summary |
| :--- | :--- |
| `users` | `id`, `first_name`, `last_name`, `email` (unique, lowercase), `password_hash`, `role`, `is_active`, `graduation_year` (optional for `admin`/`staff`/`academic`), `department` |
| `announcements` | `id`, `title`, `content`, `author`, `created_at` |
| `job_postings` | `id`, `title` (required, max 120 chars), `company` (required), `city` (optional), `employment_type`, `description` (optional), `application_url` (optional), `is_active`, `created_at`, `posted_by` (FK → `users.id`) |
| `applications` | `id`, `job_posting_id` (FK → `job_postings.id`), `user_id` (FK → `users.id`), `status`, `cover_letter`, `applied_at` |

See [ddd.md](ddd.md) for full constraints, indexes, relationships, and the Mermaid ER diagram.

---

## Brand Guidelines ([brand.md](brand.md))

The institutional brand identity for **İstanbul Üniversitesi — Yönetim Bilişim Sistemleri (İÜ YBS)**, including the *Bosphorus Night & Imperial Gold* color palette, tone of voice, and ready-to-use CSS variables, is documented in **[brand.md](brand.md)**.

---

## Design System ([design.md](design.md))

The complete `awesome-design-md`-style specification — color & typography tokens (`Plus Jakarta Sans`, `Inter`, `JetBrains Mono`), spacing/radius rules, GPU-composited motion/animation tokens, component specs, and AI agent prompt guide — is documented in **[design.md](design.md)**.

---

## Environment Variables

Secret configuration is stored in `.env` (ignored by Git via `.gitignore`), with [.env.example](.env.example) provided as a template:

```powershell
Copy-Item .env.example .env
```

| Variable | Required (Prod) | Secret | Description |
| :--- | :--- | :--- | :--- |
| `DATABASE_URL` | Yes | Yes | Full PostgreSQL connection URL (on Render, use **Internal Database URL**; `postgres://` and `postgresql://` are normalized automatically) |
| `SECRET_KEY` | Yes | Yes | Random secret key used to HMAC-sign session cookies (`alumni_user_id`) and password reset tokens |
| `APP_ENV` | Yes | No | Environment mode (`production` in live deployment, `development` locally) |
| `APP_BASE_URL` | Recommended | No | Public base URL without trailing slash (e.g. `https://alumni-tracking-brm7.onrender.com`) for password reset email links |
| `WEB_CONCURRENCY` | No | No | Uvicorn worker count (defaults to `1` to fit 512 MB RAM plans) |
| `ADMIN_EMAIL` | No | No | If set together with `ADMIN_PASSWORD`, `start.sh` automatically creates/promotes this admin user on startup |
| `ADMIN_PASSWORD` | No | Yes | Password (min 6 chars) for automatic initial admin creation |
| `POSTGRES_USER` | Local only | No | Local `docker-compose.yml` PostgreSQL username |
| `POSTGRES_PASSWORD` | Local only | Yes | Local `docker-compose.yml` PostgreSQL password (use alphanumeric chars if embedded in URLs) |
| `POSTGRES_DB` | Local only | No | Local `docker-compose.yml` database name |
| `MAIL_HOST` | Yes (for mail) | No | Outgoing SMTP host (e.g. `live.smtp.mailtrap.io` or `sandbox.smtp.mailtrap.io`) |
| `MAIL_PORT` | Yes (for mail) | No | Outgoing SMTP port (`587` or `2525`) |
| `MAIL_USERNAME` | Yes (for mail) | No | Mailtrap SMTP username (e.g. `api`) |
| `MAIL_PASSWORD` | Yes (for mail) | Yes | Mailtrap SMTP password / API token |
| `MAIL_FROM` | Yes (for mail) | No | Default sender email address |
| `MAIL_REDIRECT` | No | No | Optional development catch-all address to redirect all outgoing emails |
| `GEMINI_API_KEY` | Yes (for AI) | Yes | Google Gemini API key (stored only in `.env` / platform secrets, ignored by Git) |
| `GEMINI_MODEL` | No | No | Gemini model name (e.g. `gemini-2.5-flash`) |

---

## Running the Project Locally

Start the web application (with hot-reload) and PostgreSQL database with Docker Compose:

```powershell
docker compose up -d --build
docker compose exec web alembic upgrade head
```

Optionally seed the database with sample data or create an admin user:

```powershell
docker compose exec web python -m database.seed --reset --seed 42
docker compose exec web python -m database.create_admin --email admin@istanbul.edu.tr --password ChangeMe123
```

---

## Deployment (Render.com + Neon PostgreSQL — Docker)

* **Live URL:** [https://alumni-tracking-brm7.onrender.com/](https://alumni-tracking-brm7.onrender.com/)

The repository is production-ready for **Render.com (Free Plan, Docker Runtime)** paired with **Neon Serverless PostgreSQL (Free Plan, no 30-day expiration)**:

### Production & CI/CD Files
* **`.github/workflows/ci.yml`**: GitHub Actions CI gate (`timeout-minutes: 10`) — on every push/PR to `main`, builds the Docker image, starts a test PostgreSQL 16 container, runs the container (executing Alembic migrations), and verifies `GET /api/health` returns `200`.
* **`Dockerfile`**: Pinned `python:3.12-slim` image with cached dependency installation, non-root `appuser`, built-in Python `/health` `HEALTHCHECK`, and no `--reload`.
* **`start.sh`**: Container entrypoint script — automatically runs `alembic upgrade head`, optionally bootstraps the initial admin user (`ADMIN_EMAIL` + `ADMIN_PASSWORD`), and starts Uvicorn with `exec` on `0.0.0.0:${PORT:-8000}` (`--workers 1 --proxy-headers --forwarded-allow-ips="*"`).
* **`.dockerignore`**: Excludes `.env`, `.git`, `.github`, virtual environments, local logs, Postman files, and Compose/Markdown files from the image.
* **`render.yaml`**: Render Blueprint defining the Free Docker Web Service (`alumni-tracking`) in `frankfurt` with `healthCheckPath: /api/health` and `autoDeployTrigger: checksPass` (deploys automatically only after GitHub CI passes).
* **`database/create_admin.py`**: Idempotent CLI / startup helper to create or promote the first `admin` user.

### Step 1 — Create Free Database on Neon (`neon.tech`)
1. Sign in at https://neon.tech with GitHub and click **New Project**.
2. Set **Postgres version** to `16` (or `17`) and **Region** to **`AWS Europe (Frankfurt) — eu-central-1`**.
3. Click **Connect**, select **Connection string**, and copy the `postgresql://...?sslmode=require` URL.

### Step 2 — Deploy Docker Web Service on Render (`render.com`)
* **Option A — One-Click Blueprint (`render.yaml`):** In Render Dashboard, click **New + → Blueprint**, connect your GitHub repository, and paste your Neon `DATABASE_URL` along with `APP_BASE_URL`, `MAIL_*`, and `GEMINI_API_KEY`.
* **Option B — Manual Web Service:**
  1. Click **New + → Web Service** → connect your GitHub repository → select **Language: `Docker`**, branch **`main`**, region **`Frankfurt (EU Central)`**, plan **`Free`**.
  2. Under **Advanced**, set **Health Check Path** to `/health` (or `/api/health`). Leave **Docker Command** empty (`Dockerfile` runs `/app/start.sh` automatically).
  3. Add the environment variables from the table above (`DATABASE_URL` = Neon URL, `SECRET_KEY`, `APP_ENV=production`, `APP_BASE_URL`, `MAIL_*`, `GEMINI_*`, and optionally `ADMIN_EMAIL` + `ADMIN_PASSWORD`).

### Seeding Sample Data Against Neon
* **Migrations** run automatically on every container start via `start.sh`.
* **Initial Admin** is created automatically on startup if `ADMIN_EMAIL` and `ADMIN_PASSWORD` environment variables are set.
* **Sample Data (Optional):** Run the seeder once from your local machine using your Neon connection string:
  ```powershell
  $env:DATABASE_URL="postgresql://...?sslmode=require"   # Neon Connection String
  python -m database.seed --seed 42
  ```
