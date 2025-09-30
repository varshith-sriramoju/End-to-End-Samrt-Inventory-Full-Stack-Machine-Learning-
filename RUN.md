## SmartInventory Run & Verification Guide

This document is an operational checklist for bringing the stack up cleanly, verifying core components, and switching to a production‑like mode. Follow steps in order. All commands assume Windows PowerShell (Docker Desktop running).

---
### 0. Overview
Services: web (Django), db (MySQL 8), redis, celery (worker), celery-beat (scheduler).
Entry scripts perform idempotent migrations; seeding controlled by `SEED_SAMPLE_DATA`.

---
### 1. Prerequisites
| Requirement | Check Command | Notes |
|-------------|---------------|-------|
| Docker Desktop | `docker --version` | Must be running |
| Free Ports | See below | 3001 (web), 6379 (redis) free |
| Node.js (optional UI) | `node -v` | v18+ recommended |
| Git | `git --version` | For cloning/updates |

---
### 2. File Integrity Checklist
Open each file and verify the listed items.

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

#### 2.1 `.env`
Required initial dev values:
```
APP_ENV=dev
APP_HOST=127.0.0.1
APP_PORT=3001
DEBUG=True
SEED_SAMPLE_DATA=true   # disable after first run
VITE_API_URL=http://localhost:3001
```
Ensure DB credentials (dev): `DB_USER=root`, `DB_PASSWORD=root`, `DATABASE_URL` derived correctly.

#### 2.2 `.env.example`
Matches structure of `.env`; includes all variables (update if you add new required ones).

#### 2.3 `docker-compose.yml`
Check:
- Services: db, redis, web, celery, celery-beat
- `web` uses `command: ["bash","scripts/entrypoint.sh"]`
- Port mapping: `${APP_PORT:-3001}:${APP_PORT:-3001}`
- Healthchecks present for db & redis

#### 2.4 `Dockerfile`
Confirm:
- No secrets baked in
- Defaults: `APP_HOST=127.0.0.1`, `APP_PORT=3001`
- Does NOT run `collectstatic` (handled at runtime)

#### 2.5 `requirements.txt`
Contains: `Django`, `djangorestframework`, `celery`, `redis`, `mysqlclient`, `django-redis`, `gunicorn`, `dj-database-url`.

#### 2.6 `smartinventory/settings.py`
Verifies:
- Reads `DATABASE_URL`
- Redis cache backend uses `REDIS_URL`
- CORS / CSRF align with `.env`

#### 2.7 `scripts/entrypoint.sh`
Dev branch: makemigrations, migrate, optional seeding, runserver.
Prod branch: collectstatic, migrate, gunicorn.

#### 2.8 `scripts/entrypoint.celery.sh`
Runs migrations then starts worker or beat based on first arg.

#### 2.9 `scripts/generate_sample_data.py`
Uses `get_or_create`; safe to run multiple times (sales rows accumulate).

#### 2.10 `ml/scripts/train.py`
Calls `django.setup()` before model usage.

#### 2.11 Frontend (`src/`)
Any API calls must use `import.meta.env.VITE_API_URL` or config indirection—avoid hardcoded legacy ports.

---
### 3. First Build & Startup
```powershell
docker compose build
docker compose up -d
```
Verify containers:
```powershell
docker compose ps
```
Expect all services `running` after db healthcheck.

---
### 4. Log Inspection
```powershell
docker compose logs -f web
```
Look for (in order):
1. Migrations output
2. Optional seeding lines (`[entrypoint] Seeding sample data`)
3. `Starting Django runserver on 127.0.0.1:3001`

Check db & redis briefly:
```powershell
docker compose logs -f db
docker compose logs -f redis
```
Ctrl+C to stop tailing.

---
### 5. Basic Smoke Test
Visit: http://localhost:3001

Create superuser:
```powershell
docker compose exec web python manage.py createsuperuser
```
Check unapplied migrations (should return none with `[ ]`):
```powershell
docker compose exec web python manage.py showmigrations | Select-String "\[ \]"
```

---
### 6. Celery Validation
List tasks:
```powershell
docker compose exec web celery -A smartinventory inspect registered
```
Tail worker:
```powershell
docker compose logs -f celery
```

---
### 7. Sample Data Verification
Shell:
```powershell
docker compose exec web python manage.py shell
```
Python inside shell:
```python
from apps.core.models import Store, Product
from apps.data_management.models import SalesData
print(Store.objects.count(), Product.objects.count(), SalesData.objects.count())
exit()
```
Re-seed manually (if counts low):
```powershell
docker compose exec web python scripts/generate_sample_data.py
```
Disable auto-seeding once satisfied:
```powershell
(Get-Content .env).Replace('SEED_SAMPLE_DATA=true','SEED_SAMPLE_DATA=false') | Set-Content .env
docker compose restart web
```

---
### 8. Test Suite
```powershell
docker compose exec web python -m pytest -q
docker compose exec web python -m pytest --cov=smartinventory --cov-report=term-missing
```

---
### 9. Manual Model Training
```powershell
docker compose exec web python ml/scripts/train.py --model-name local_test
```
Then verify `MLModel` entry via Django admin or shell.

---
### 10. Switch to Production-like Mode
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
### 11. Operational Cheat Sheet
| Action | Command |
|--------|---------|
| Status | `docker compose ps` |
| Logs (web) | `docker compose logs -f web` |
| Migrations | `docker compose exec web python manage.py migrate` |
| DB health | `docker compose exec db mysql -uroot -proot -e "SELECT 1;"` |
| Task list | `docker compose exec web celery -A smartinventory inspect registered` |
| Re-seed | `docker compose exec web python scripts/generate_sample_data.py` |
| Collect static (prod) | `docker compose exec web python manage.py collectstatic --noinput` |
| Full reset (DANGEROUS) | `docker compose down -v` |

---
### 12. Troubleshooting Matrix
| Symptom | Cause | Remedy |
|---------|-------|--------|
| Web waits for DB | MySQL not healthy yet | Check `docker compose logs db` |
| 500 errors | Missing migrations | Run migrate manually |
| Celery tasks missing | Import/autodiscovery issue | Ensure `tasks.py` in each app |
| CORS errors | Origin not in list | Update `CORS_ALLOWED_ORIGINS` & restart |
| Static 404 in prod | No collectstatic run | Run collectstatic manually |
| Model missing | No trained model active | Run training script |

---
### 13. Final Readiness Checklist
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
### 14. Optional Enhancements
- Add `/healthz` endpoint (DB + Redis ping)
- Add Flower for task monitoring
- Introduce MySQL init SQL for non-root user
- Structured JSON-only logging for aggregation
- Makefile / preflight script (`make up`, `make test`)

---
### 15. Manual (Non-Docker) Local Run
Use this only if you want to run services directly on your host for debugging. Docker workflow is preferred.

#### 15.1 Requirements
- Python 3.11 installed (`python --version`)
- MySQL 8 running locally (or use SQLite for quick test)
- Redis server (optional if you disable Celery features)

#### 15.2 Create Virtual Environment
```powershell
python -m venv .venv
\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

#### 15.3 Configure `.env`
Either copy from example and adjust for local MySQL:
```
APP_ENV=dev
DEBUG=True
APP_HOST=127.0.0.1
APP_PORT=3001
DB_NAME=smartinventory2
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=root
DATABASE_URL=mysql://root:root@127.0.0.1:3306/smartinventory2
REDIS_URL=redis://127.0.0.1:6379/0
CELERY_BROKER_URL=${REDIS_URL}
CELERY_RESULT_BACKEND=${REDIS_URL}
SEED_SAMPLE_DATA=true
```
For a zero‑dependency quick smoke test you can temporarily fall back to SQLite:
```
DATABASE_URL=sqlite:///db.sqlite3
REDIS_URL=redis://localhost:6379/0   # or leave unused
```

#### 15.4 Prepare Database
Create DB if using MySQL:
```sql
CREATE DATABASE smartinventory2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

#### 15.5 Run Migrations & (Optional) Seed
```powershell
python manage.py migrate
python scripts/generate_sample_data.py  # if SEED_SAMPLE_DATA=true or manual
```

#### 15.6 Start Django Dev Server
```powershell
python manage.py runserver 127.0.0.1:3001
```
Visit: http://localhost:3001

#### 15.7 Start Celery Worker & Beat (Separate Terminals)
```powershell
celery -A smartinventory worker --loglevel=info -O fair
```
```powershell
celery -A smartinventory beat --loglevel=info
```

#### 15.8 Manual Model Training
```powershell
python ml/scripts/train.py --model-name local_no_docker
```

#### 15.9 Deactivate Environment
```powershell
deactivate
```

#### 15.10 Notes
- Gunicorn not required for local dev (`runserver` fine).
- Ensure Windows firewall not blocking MySQL or Redis ports.
- For reliability testing, prefer Docker path again.

---
© SmartInventory Project – Run Guide
