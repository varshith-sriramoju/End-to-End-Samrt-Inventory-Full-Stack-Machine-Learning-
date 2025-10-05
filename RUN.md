## SmartInventory Run & Verification Guide

Run the project two ways:
1. Docker (recommended – reproducible, isolated)
2. Without Docker (direct on host – for quick debugging)

Pick ONE path and follow its numbered steps in order. Afterward, use the Reference section for recurring commands.

---
### 0. Overview
Services: web (Django API + admin), db (MySQL 8), redis (cache/broker), celery (worker), celery-beat (scheduler).
Entry scripts perform idempotent migrations; optional data seeding controlled by `SEED_SAMPLE_DATA`.

---
### 1. Prerequisites (Both Modes)
| Requirement | Check Command | Notes |
|-------------|---------------|-------|
| Docker Desktop | `docker --version` | Must be running |
| Free Ports | See below | 3001 (web), 6379 (redis) free |
| Node.js (optional UI) | `node -v` | v18+ recommended |
| Git | `git --version` | For cloning/updates |

---
### 2. Step-by-Step: Docker Workflow

#### 2.1 Copy & Adjust Environment
```powershell
Copy-Item .env.example .env -ErrorAction SilentlyContinue
```
Open `.env` and ensure (initial dev):
```
APP_ENV=dev
APP_HOST=127.0.0.1
APP_PORT=3001
DEBUG=True
SEED_SAMPLE_DATA=true
VITE_API_URL=http://localhost:3001
DB_USER=smartinventory
DB_PASSWORD=smartinventory@123
DATABASE_URL=mysql://smartinventory:smartinventory%40123@db:3306/smartinventory2
```

#### 2.2 Check Required Ports Are Free
```powershell
Get-NetTCPConnection -LocalPort 3001 -ErrorAction SilentlyContinue
Get-NetTCPConnection -LocalPort 6379 -ErrorAction SilentlyContinue
```
If output empty → free. Otherwise free/adjust port.

#### 2.3 Build & Start Containers
```powershell
docker compose up -d --build
```

#### 2.4 Follow Logs Until Ready
```powershell
docker compose logs -f web
```
Look for migrations, optional seeding, then `Starting Django runserver` (dev) or gunicorn worker lines (prod).

#### 2.5 Health Check
```powershell
Invoke-WebRequest http://localhost:3001/healthz | Select-Object StatusCode
```
Expect `200`.

#### 2.6 Create Admin User
```powershell
docker compose exec web python manage.py createsuperuser
```

#### 2.7 (Optional) View Celery Tasks
```powershell
docker compose exec web celery -A smartinventory inspect registered
```

#### 2.8 (Optional) Run Test Suite
```powershell
docker compose exec web pytest -q
```

#### 2.9 (Optional) Manual Model Training
```powershell
docker compose exec web python ml/scripts/train.py --model-name local_test
```

#### 2.10 Disable Auto Seeding After First Run
```powershell
(Get-Content .env).Replace('SEED_SAMPLE_DATA=true','SEED_SAMPLE_DATA=false') | Set-Content .env
docker compose restart web
```

#### 2.11 Switch to Production-like Mode Later
```powershell
(Get-Content .env).Replace('APP_ENV=dev','APP_ENV=prod').Replace('DEBUG=True','DEBUG=False').Replace('SEED_SAMPLE_DATA=true','SEED_SAMPLE_DATA=false') | Set-Content .env
docker compose up -d --build
```

#### 2.12 Common One-Liners
Rebuild only web after dependency changes:
```powershell
docker compose up -d --build web
```
Wait until health passes (max ~60s):
```powershell
for ($i=0; $i -lt 30; $i++) { try { Invoke-WebRequest http://localhost:3001/healthz -UseBasicParsing | Out-Null; Write-Host 'Ready'; break } catch { Start-Sleep 2 } }
```
Full reset (DANGEROUS – wipes DB):
```powershell
docker compose down -v
```

---
### 3. Step-by-Step: Without Docker (Host Run)

Use only if you need faster inner-loop debugging or to attach native profilers.

#### 3.1 Python Environment
```powershell
python -m venv .venv
\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

#### 3.2 Configure Local `.env`
```
APP_ENV=dev
DEBUG=True
APP_HOST=127.0.0.1
APP_PORT=3001
DB_NAME=smartinventory2
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=smartinventory
DB_PASSWORD=smartinventory@123
DATABASE_URL=mysql://smartinventory:smartinventory%40123@127.0.0.1:3306/smartinventory2
REDIS_URL=redis://127.0.0.1:6379/0
CELERY_BROKER_URL=${REDIS_URL}
CELERY_RESULT_BACKEND=${REDIS_URL}
SEED_SAMPLE_DATA=true
```
Or use SQLite for a super quick smoke test:
```
DATABASE_URL=sqlite:///db.sqlite3
```

#### 3.3 Create Database (MySQL)
```sql
CREATE DATABASE smartinventory2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

#### 3.4 Apply Migrations & (Optional) Seed
```powershell
python manage.py migrate
python scripts/generate_sample_data.py
```

#### 3.5 Start Django Dev Server
```powershell
python manage.py runserver 127.0.0.1:3001
```
Browse http://localhost:3001 (admin at /admin).

#### 3.6 Start Celery (Two Terminals)
```powershell
celery -A smartinventory worker --loglevel=info -O fair
```
```powershell
celery -A smartinventory beat --loglevel=info
```

#### 3.7 Train Model Manually
```powershell
python ml/scripts/train.py --model-name local_no_docker
```

#### 3.8 Run Tests
```powershell
pytest -q
```

#### 3.9 Deactivate
```powershell
deactivate
```

---
### 4. Reference: Configuration & Files
Confirm these baseline expectations.

#### 1.1 Checking Ports Are Free (Windows PowerShell)
Run before first `docker compose up`:
```powershell
# Check if port 3001 (web) is in LISTENING state
Get-NetTCPConnection -LocalPort 3001 -ErrorAction SilentlyContinue | Format-Table -AutoSize

# Check if port 6379 (redis) is in LISTENING state
Get-NetTCPConnection -LocalPort 6379 -ErrorAction SilentlyContinue | Format-Table -AutoSize

# Alternative (older systems) using netstat:
netstat -ano | Select-String ":3001"
netstat -ano | Select-String ":6379"

# If something is using the port, find its process:
Get-Process -Id (Get-NetTCPConnection -LocalPort 3001).OwningProcess

# Kill (only if you are sure) - replace <PID> with the number found:
Stop-Process -Id <PID> -Force
```
If no rows are returned, the port is free. If a process shows up, free the port or change `APP_PORT` in `.env` and adjust documentation references.

#### 4.1 `.env.example`
Matches structure of `.env`; includes all variables (update if you add new required ones).

#### 4.2 `docker-compose.yml`
Check:
- Services: db, redis, web, celery, celery-beat
- `web` uses `command: ["bash","scripts/entrypoint.sh"]`
- Port mapping: `${APP_PORT:-3001}:${APP_PORT:-3001}`
- Healthchecks present for db & redis

#### 4.3 `Dockerfile`
Confirm:
- No secrets baked in
- Defaults: `APP_HOST=127.0.0.1`, `APP_PORT=3001`
- Does NOT run `collectstatic` (handled at runtime)

#### 4.4 `requirements.txt`
Contains: `Django`, `djangorestframework`, `celery`, `redis`, `mysqlclient`, `django-redis`, `gunicorn`, `dj-database-url`.

#### 4.5 `smartinventory/settings.py`
Verifies:
- Reads `DATABASE_URL`
- Redis cache backend uses `REDIS_URL`
- CORS / CSRF align with `.env`

#### 4.6 `scripts/entrypoint.sh`
Dev branch: makemigrations, migrate, optional seeding, runserver.
Prod branch: collectstatic, migrate, gunicorn.

#### 4.7 `scripts/entrypoint.celery.sh`
Runs migrations then starts worker or beat based on first arg.

#### 4.8 `scripts/generate_sample_data.py`
Uses `get_or_create`; safe to run multiple times (sales rows accumulate).

#### 4.9 `ml/scripts/train.py`
Calls `django.setup()` before model usage.

#### 4.10 Frontend (`src/`)
Any API calls must use `import.meta.env.VITE_API_URL` or config indirection—avoid hardcoded legacy ports.

---
### 5. Production-like Mode (Docker)
Edit `.env`:
```
APP_ENV=prod
DEBUG=False
SEED_SAMPLE_DATA=false
SECRET_KEY=<strong-secret>
DB_USER=smartinventory
DB_PASSWORD=smartinventory@123
DATABASE_URL=mysql://smartinventory:smartinventory%40123@db:3306/smartinventory2
```
Recreate:
```powershell
docker compose down
docker compose up -d --build
```
Check logs for gunicorn startup.

---
### 6. Operational Cheat Sheet
| Action | Command |
|--------|---------|
| Status | `docker compose ps` |
| Logs (web) | `docker compose logs -f web` |
| Migrations | `docker compose exec web python manage.py migrate` |
| DB health (root) | `docker compose exec db mysql -uroot -proot -e "SELECT 1;"` |
| DB health (non-root) | `docker compose exec db mysql -usmartinventory -psmartinventory@123 -e "SELECT 1;"` |
| Task list | `docker compose exec web celery -A smartinventory inspect registered` |
| Re-seed | `docker compose exec web python scripts/generate_sample_data.py` |
| Collect static (prod) | `docker compose exec web python manage.py collectstatic --noinput` |
| Full reset (DANGEROUS) | `docker compose down -v` |

---
### 7. Troubleshooting Matrix
| Symptom | Cause | Remedy |
|---------|-------|--------|
| Web waits for DB | MySQL not healthy yet | Check `docker compose logs db` |
| 500 errors | Missing migrations | Run migrate manually |
| Celery tasks missing | Import/autodiscovery issue | Ensure `tasks.py` in each app |
| CORS errors | Origin not in list | Update `CORS_ALLOWED_ORIGINS` & restart |
| Static 404 in prod | No collectstatic run | Run collectstatic manually |
| Model missing | No trained model active | Run training script |

---
### 8. Final Readiness Checklist
| Item | Status (✓ when done) |
|------|----------------------|
| `.env` configured (prod vars later) | |
| Containers build & run | |
| Migrations applied | |
| Superuser created | |
| Sample data loaded (optional) | |
| Celery tasks visible | |
| Tests pass | |
| Gunicorn runs in prod mode | |

---
### 9. Optional Enhancements
- Add Flower for task monitoring (`mher/flower`) service in compose
- Introduce MySQL init SQL for creating `smartinventory` user automatically (if you remove defaults)
- Structured JSON-only logging for aggregation (standardize formatters)
- Makefile / preflight PowerShell script (`./scripts/dev.ps1 up|test|reseed`)
- CI pipeline (GitHub Actions) running lint & tests on PR

---
© SmartInventory Project – Run Guide
