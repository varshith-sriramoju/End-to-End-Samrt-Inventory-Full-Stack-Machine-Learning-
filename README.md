# SmartInventory - Retail Forecasting Platform
https://smartinventoryreact.netlify.app/

End-to-end inventory forecasting & analytics: data ingestion, ML demand prediction, dashboards, and automated model retraining.

---
## 🚀 Quick Start (Development)
```bash
git clone <repository-url>
cd <repo-folder>
cp .env.example .env   # adjust values if needed
docker compose up --build
```
Visit: http://localhost:8000

Optional frontend (separate dev server):
```bash
npm install
npm run dev   # http://localhost:5173
```

---
## 📦 Stack
- Frontend: Vite + React + TypeScript + Tailwind
- Backend: Django 5 + DRF
- ML: pandas, scikit-learn, joblib
- Database: MySQL 8
- Cache & Queue: Redis + Celery (worker + beat)
- Orchestration: Docker Compose (single file)
- Observability: Prometheus (optional), structured logging

```
┌───────────┐   ┌────────────────────┐   ┌──────────────┐
│  Vite UI  │◄─►│ Django + DRF API   │◄─►│  Celery       │
└───────────┘   └────────────────────┘   │  (ML + tasks)│
                 │        ▲              └────┬─────────┘
                 │        │                   │
             ┌───────┐ ┌───────┐        ┌─────────┐
             │ MySQL │ │ Redis │        │  Files  │ (models, static, media)
             └───────┘ └───────┘        └─────────┘
```

---
## 🔧 Development Workflow
The `web` container automatically (on start): migrations, collectstatic (dev tolerant), optional sample data seeding, then runs Django dev server (or gunicorn when `APP_ENV=prod`).

Key commands:
```bash
docker compose logs -f web
docker compose exec web python manage.py createsuperuser
docker compose exec web python scripts/generate_sample_data.py   # manual re-seed
```

Manual model training:
```bash
docker compose exec web python ml/scripts/train.py --model-name baseline_v1
```

---
## 🗄️ Database (MySQL 8)
Default dev credentials (root) are defined in `.env`. For production:
1. Create a dedicated user with limited privileges.
2. Set `DB_USER`, `DB_PASSWORD` and regenerate `DATABASE_URL`.

Create external DB example:
```sql
CREATE DATABASE smartinventory2 CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'smartinventory'@'%' IDENTIFIED BY 'smartinventory@123';
GRANT ALL PRIVILEGES ON smartinventory2.* TO 'smartinventory'@'%';
FLUSH PRIVILEGES;
```

Health check:
```bash
docker compose exec db mysql -uroot -proot -e "SELECT 1;"
```

Backup (simple dump):
```bash
docker compose exec db mysqldump -uroot -proot smartinventory2 > backup.sql
```

Reset ALL data (MySQL, Redis, static, media):
```bash
docker compose down -v   # DANGEROUS
```

Connection reuse (optional): add to `.env` then in settings if needed:
```bash
DATABASE_CONN_MAX_AGE=60
```

---
## 🌱 Sample Data Seeding
Controlled by `SEED_SAMPLE_DATA=true` in `.env` (dev only). On container start it:
1. Runs migrations.
2. Generates stores/products/year of sales (if script present and flag true).
3. Exports a sample CSV.

Turn OFF after first load to speed subsequent startups:
```bash
SEED_SAMPLE_DATA=false
```
Manual re-seed:
```bash
docker compose exec web python scripts/generate_sample_data.py
```

Seeding script is idempotent for existing objects (uses `get_or_create`); sales rows will accumulate if rerun—truncate manually if needed.

---
## ⚙️ Environment Variables
All runtime configuration lives in a single `.env` (copied from `.env.example`).

Core:
```
APP_ENV=dev|prod
DEBUG=True|False
SECRET_KEY=change-me
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,web
APP_HOST=127.0.0.1
APP_PORT=3001
```

CORS / CSRF:
```
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:3001,http://127.0.0.1:3001
```

Database:
```
DB_NAME=smartinventory2
DB_HOST=db
DB_PORT=3306
DB_USER=root            # dev only; replace in prod
DB_PASSWORD=root
DB_ROOT_PASSWORD=root
DATABASE_URL=mysql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/${DB_NAME}
```

Redis / Celery:
```
REDIS_HOST=redis
REDIS_PORT=6379
REDIS_DB=0
REDIS_URL=redis://${REDIS_HOST}:${REDIS_PORT}/${REDIS_DB}
CELERY_BROKER_URL=${REDIS_URL}
CELERY_RESULT_BACKEND=${REDIS_URL}
CELERY_WORKER_CONCURRENCY=2
CELERY_TASK_TIME_LIMIT=300
```

ML / App:
```
MODEL_RETRAIN_THRESHOLD=0.15
PREDICTION_CACHE_TTL=3600
BATCH_SIZE=1000
```

Gunicorn (prod mode):
```
GUNICORN_WORKERS=3
GUNICORN_TIMEOUT=120
```

Seeding & Observability:
```
SEED_SAMPLE_DATA=true
PROMETHEUS_ENABLED=True
SENTRY_DSN=
```

Frontend (Vite):
```
VITE_API_URL=http://localhost:3001
```

File constraints (not yet enforced in code):
```
MAX_UPLOAD_SIZE=50MB
ALLOWED_FILE_TYPES=csv,xlsx
```

When adding new required vars, update both `.env` and `.env.example`.

---
## 📡 API (Selected)
```
POST /api/auth/login/
POST /api/data/upload/
GET  /api/predict/?sku_id=...&store_id=...
POST /api/predict/batch/
POST /api/models/retrain/
GET  /api/models/
```
Example:
```javascript
const res = await fetch(`/api/predict/?sku_id=SKU001&store_id=STORE001`, {
  headers: { Authorization: `Token ${token}` }
});
```

---
## 🤖 ML Pipeline
- Gradient Boosting Regressor (baseline)
- Feature engineering: lags, rolling windows, seasonality, price dynamics
- Persistence: model + encoders saved via `MLModel` entries
- Retraining: scheduled Celery beat tasks

Train manually:
```bash
docker compose exec web python ml/scripts/train.py --model-name test_run
```

---
## 🧪 Testing
```bash
docker compose exec web python -m pytest
docker compose exec web python -m pytest --cov=smartinventory --cov-report=html
```

---
## 🐳 Useful Docker Commands
```bash
docker compose up -d
docker compose logs -f web
docker compose exec web python manage.py createsuperuser
docker compose down
docker compose down -v   # destroys data
```

---
## 🛡 Production Hardening Checklist
- SECRET_KEY rotated & not in VCS
- DEBUG=False
- SEED_SAMPLE_DATA=false
- Non-root DB user with least privileges
- Trim CORS / CSRF origins to real domains
- Add HTTPS + secure cookies (e.g. `CSRF_COOKIE_SECURE=True`)
- Increase Gunicorn workers based on CPU: `(cores * 2) + 1`
- Monitoring & alerting (Prometheus / Sentry)
- Regular DB backups & restore test

---
## 🔍 Troubleshooting
| Issue | Command / Action |
|-------|------------------|
| Check db health | `docker compose exec db mysql -uroot -proot -e "SELECT 1;"` |
| Migration problems | `docker compose exec web python manage.py migrate --plan` |
| Static files missing | `docker compose exec web python manage.py collectstatic --noinput` |
| Re-seed sample data | `docker compose exec web python scripts/generate_sample_data.py` |
| Clear volumes (DANGEROUS) | `docker compose down -v` |
| Celery task list | `docker compose exec web celery -A smartinventory inspect registered` |
| View worker logs | `docker compose logs -f celery` |

---
## 🤝 Contributing
1. Fork & branch
2. Add tests for changes
3. Run lint & tests
4. Open PR with context

---
## 📄 License
MIT (see `LICENSE`).

---
## 🆘 Support
- GitHub Issues for bugs/requests
- Generated API docs: `/docs/`

---
© SmartInventory Project
