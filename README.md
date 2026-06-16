# DineFlow Restaurant POS Server

DineFlow Restaurant POS Server core services with authentication, payments, and notifications.

## Setup

```bash
cp env.template .env
uv sync --all-extras
uv run alembic upgrade head
make run
```

## Features

- **Auth** — OTP + password login, JWT access/refresh tokens, logout blacklist, refresh rotation
- **Users** — profile management
- **Payments** — Cashfree integration with webhook verification and idempotency
- **Notifications** — FCM + WebSocket delivery (broadcast requires superuser)

## API docs

- Swagger: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Commands

```bash
make sync       # Install dependencies (uv)
make migrate    # Apply Alembic migrations
make run        # Development server
make celery     # Background worker
make test       # pytest
make lint       # ruff
make typecheck  # mypy
make coverage   # pytest with coverage report
```

## Structure

```
main.py                 # app = create_app()
app/
├── core/
│   ├── factory.py      # Application factory (middleware, routes, WS)
│   ├── repository.py   # BaseRepository[ModelT]
│   ├── schemas.py      # Shared API response DTOs
│   ├── token_service.py
│   ├── health.py, rate_limit.py, webhook_idempotency.py
│   └── ...
└── features/
    ├── auth/           # router → AuthService + OTPService
    ├── users/          # router → UserProfileService + UserRepository
    ├── payments/       # router → PaymentService + PaymentOrderRepository
    └── notifications/  # router → FCMService + NotificationDispatchService
```

Each feature follows: **router (HTTP) → service (business logic) → repository (persistence)**.

## Production deployment checklist

1. **Secrets** — Set strong `SECRET_KEY` and `JWT_SECRET_KEY` (≥32 chars); rotate periodically.
2. **Database** — Use PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`); run `alembic upgrade head`.
3. **Redis** — Required for OTP, token blacklist, webhook idempotency, and Celery broker.
4. **Celery** — Run worker: `celery -A app.core.celery_app worker -l info`.
5. **Firebase** — Set `FIREBASE_SERVICE_ACCOUNT_FILE` for FCM push delivery.
6. **Cashfree** — Production `CASHFREE_APP_ID`, `CASHFREE_SECRET_KEY`, and `CASHFREE_ENV=production`.
7. **CORS** — Set `CORS_ORIGINS` to your frontend domain(s) only.
8. **DEBUG** — Set `DEBUG=False` in production (enables HSTS, hides error details).
9. **Health probes** — Use `/health/live` for liveness and `/health/ready` for readiness (DB + Redis).
10. **CI** — GitHub Actions runs ruff, mypy, and pytest on push/PR.

Optional ops tooling: `uv sync --extra ops` installs Flower for Celery monitoring.

See [PROJECT_AUDIT_REPORT.md](../PROJECT_AUDIT_REPORT.md) for architecture and security review.  
See [GAPS_AND_IMPROVEMENTS.md](../GAPS_AND_IMPROVEMENTS.md) for remaining gaps, code style, libraries, and production roadmap.
