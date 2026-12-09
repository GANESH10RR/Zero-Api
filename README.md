# ZeroApi API Gateway

ZeroApi is a Django-based API gateway prototype. It provides a staff dashboard for tenant, route, and API-key management, proxies requests to configured upstreams, and records basic request usage.

## Current functionality

- Tenant and route configuration
- High-entropy API keys stored as SHA-256 hashes and shown only when generated
- API-key validation and tenant-scoped route lookup
- HTTP proxying with upstream-host allowlisting, redirect blocking, timeouts, and response-size limits
- Basic request usage records
- Staff-only management pages and API endpoints
- Local development with SQLite or Docker Compose with PostgreSQL
- A production-oriented Compose template using PostgreSQL, Gunicorn, WhiteNoise, and Caddy-managed HTTPS

## Not yet a complete production SaaS

Billing, quotas, rate limiting, load balancing, a tenant-facing developer portal, and distributed metrics/tracing are not implemented. Management is currently for staff users rather than isolated tenant accounts. The gateway also needs broader integration/load testing, operational monitoring, backup/restore procedures, and a deployment-specific security review before handling real customer traffic.

## Local development

From the project directory:

```powershell
$env:DJANGO_DEBUG = "True"
$env:DJANGO_SECRET_KEY = "local-development-only-secret"
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py createsuperuser
.\venv\Scripts\python.exe manage.py runserver
```

Open `http://127.0.0.1:8000/` and sign in with the superuser. Run tests with:

```powershell
$env:DJANGO_DEBUG = "True"
$env:DJANGO_SECRET_KEY = "local-development-only-secret"
.\venv\Scripts\python.exe manage.py test
```

## Local Docker development

Make sure Docker Desktop is running, then run:

```powershell
docker compose up --build
```

The development Compose file runs Django and PostgreSQL for local use. It is not the public deployment configuration.

## Single-server deployment with Docker Compose

This deployment template is for a Linux server with Docker Compose, a DNS name, and ports 80/443 available. DNS for the chosen name must point to the server. Do not deploy using example values.

1. Copy `.env.example` to `.env.production` and replace every example value. Generate a Django secret, for example:

   ```powershell
   .\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

   Set `DJANGO_ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DOMAIN`, and the exact comma-separated `GATEWAY_ALLOWED_UPSTREAM_HOSTS` for your deployment. Use a unique database password and keep `.env.production` private; it is excluded from Git.

2. On the server, run migrations once:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml run --rm web python manage.py migrate --noinput
   ```

3. Build and start the services:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml up --build -d
   ```

   Caddy obtains and renews HTTPS certificates when the DNS name points to the server and ports 80/443 are reachable. PostgreSQL is not published to the public host.

4. Create the first staff account:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml exec web python manage.py createsuperuser
   ```

5. Check status and logs:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml ps
   docker compose --env-file .env.production -f docker-compose.prod.yml logs -f web caddy
   ```

The production Compose file does not configure automated database backups or high availability. Set up and test backups, monitor the service, and verify recovery before relying on it.

## Gateway request flow

1. Create a tenant, route, and API key in the staff dashboard.
2. Send a request to `/gateway/<configured-path>` with the key in `X-API-Key`.
3. ZeroApi checks the key and tenant, confirms the route, forwards to the configured upstream, and records the result.

Use only upstream hostnames listed in `GATEWAY_ALLOWED_UPSTREAM_HOSTS` in production.

## License

MIT
