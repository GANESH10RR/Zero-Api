# ZeroApi API Gateway

**ZeroApi is a small API gateway project built with Django.** It lets you create a gateway address for an API, protect that address with an API key, forward requests to another service, and record basic usage.

> **Project status:** This is a learning/demo prototype with a production-oriented Docker example. It is not a complete or independently verified production SaaS.

## What does an API gateway do?

Imagine a front desk in an office. A visitor gives the front desk a request; the desk checks who they are, finds the right department, and forwards the request.

ZeroApi does something similar for web APIs:

```mermaid
flowchart LR
    Client["Your app or API client"] -->|"Request + API key"| Gateway["ZeroApi gateway"]
    Gateway -->|"Check key and find route"| Config[("ZeroApi configuration")]
    Gateway -->|"Forward request"| Backend["Your upstream API"]
    Backend -->|"Response"| Gateway
    Gateway -->|"Response + usage record"| Client
```

### A few words in plain language

| Word | Meaning in this project |
|---|---|
| **Tenant** | A workspace or customer group |
| **Route** | A gateway path connected to an upstream API URL |
| **Upstream** | The backend API that should receive the request |
| **API key** | A secret token a client must send to use a gateway route |
| **Usage** | A record of a request handled by the gateway |

## What is implemented?

- A staff dashboard to create tenants, routes, and API keys
- API-key validation and tenant-specific route lookup
- Request forwarding to configured upstream URLs
- Basic request usage records
- API keys stored as hashes and shown only when generated
- A Docker setup for local development
- A separate single-server Docker Compose example with PostgreSQL and Caddy HTTPS

**Not implemented yet:** billing, quotas, rate limiting, load balancing, plugins, tenant-owned user accounts, or distributed monitoring. See [Project limitations](#project-limitations).

## Run locally on Windows

### Requirements

- Python 3.11
- VS Code or another terminal
- Docker Desktop only if you choose the Docker option below

Open PowerShell in this project folder, then run:

```powershell
py -3.11 -m venv .venv
$env:DJANGO_DEBUG = "True"
$env:DJANGO_SECRET_KEY = "local-development-only-secret"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Choose a username and password when `createsuperuser` asks. Keep the terminal running, then open **http://127.0.0.1:8000/** and sign in.

The secret above is only a local development example. **Do not use it for an internet-facing deployment.**

## Tenant rate limiting

ZeroApi uses Redis for fast, atomic tenant-based rate limiting. The limit and fixed window
are configured per tenant in the dashboard or through `POST /api/tenants/`:

```json
{
  "name": "Pro Tenant",
  "slug": "pro",
  "rate_limit": 500,
  "rate_limit_window_seconds": 60
}
```

The default is 100 requests per 60-second window. API keys remain tenant-scoped, so one
tenant's counter is stored separately from every other tenant's counter. Redis keys use the
shape `ratelimit:tenant:{tenant_id}:{window}` and never contain API keys or secrets.

After API-key and route validation, the gateway performs one atomic Redis `INCR` plus
expiration operation. The Lua script prevents simultaneous requests from losing updates or
incorrectly racing Redis expiration. Requests rejected with HTTP `429` include
`Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and
`X-RateLimit-Reset`. Successful gateway responses include the limit, remaining count, and
reset time headers.

Redis failures are controlled by `RATE_LIMIT_FAILURE_POLICY`:

- `open`: allow traffic when Redis is unavailable.
- `closed`: fail closed with HTTP `503` and a non-secret service-unavailable response.

The Docker Compose development configuration uses `open` for local convenience.
Production should use `closed` and run Redis with the application on an internal network.
Redis is not published to a host port. The production Compose file uses the internal Redis
healthcheck and recommended `closed` policy.

The tenant dashboard shows the configured limit, the requests used in the current fixed
window, remaining requests, and Redis/status state.

### Run the tests

In PowerShell, from the project folder:

```powershell
$env:DJANGO_DEBUG = "True"
$env:DJANGO_SECRET_KEY = "local-development-only-secret"
.\.venv\Scripts\python.exe manage.py test
```

## Try the gateway

After signing in to the dashboard:

1. Open **Tenants** and create a workspace, such as `Demo team` with slug `demo-team`.
2. Open **Routes**. Select `Demo team`, set the gateway path to `/hello`, and set the upstream URL to `https://httpbin.org/anything`.
3. Open **API keys**, select the same tenant, enter a name, and generate a key. Copy it when it appears; the secret is shown only once.
4. In a second PowerShell terminal, send a request. Replace the example text with your generated key:

   ```powershell
   $headers = @{ "X-API-Key" = "PASTE_YOUR_KEY_HERE" }
   Invoke-RestMethod `
     -Uri "http://127.0.0.1:8000/gateway/hello?from=demo" `
     -Headers $headers `
     -Method Get
   ```

5. Return to the dashboard and open **Usage** to see the request record.

The gateway path `/gateway/hello` matches the route path `/hello`. The upstream URL is the full destination URL; query parameters such as `?from=demo` are passed along.

## Run locally with Docker

Make sure Docker Desktop is running. From the project folder:

```powershell
docker compose up --build
```

In a second terminal, create a staff login:

```powershell
docker compose exec web python manage.py createsuperuser
```

Then open **http://localhost:8000/**. Stop the containers with **Ctrl+C**. This Compose file is for local development, not public hosting.

## How the request is handled

```mermaid
sequenceDiagram
    participant App as Client app
    participant Z as ZeroApi
    participant DB as Database
    participant API as Upstream API
    App->>Z: GET /gateway/hello + X-API-Key
    Z->>DB: Check key, tenant, and /hello route
    DB-->>Z: Route points to configured upstream URL
    Z->>API: Forward the request
    API-->>Z: Return API response
    Z->>DB: Record method, path, status, and time
    Z-->>App: Return the response
```

## Deploying with Docker on a server

The repository includes [docker-compose.prod.yml](./docker-compose.prod.yml) as a **single-server starting point**. It runs PostgreSQL privately, serves the Django app with Gunicorn and WhiteNoise, and uses Caddy to obtain HTTPS certificates.

This requires a Linux server, a domain name whose DNS points to that server, and inbound ports **80** and **443** open. Do not use the example credentials.

1. On the server, copy `.env.example` to `.env.production` and replace all example values. Generate a Django secret with Python:

   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(64))"
   ```

   Set your real `DOMAIN`, `DJANGO_ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS`. `GATEWAY_ALLOWED_UPSTREAM_HOSTS` must contain the exact upstream hostnames the gateway is allowed to call. Keep `.env.production` private; it is excluded from Git.

2. Apply database migrations:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml run --rm web python manage.py migrate --noinput
   ```

3. Build and start the services:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml up --build -d
   ```

4. Create the first staff account:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml exec web python manage.py createsuperuser
   ```

5. View status and logs:

   ```bash
   docker compose --env-file .env.production -f docker-compose.prod.yml ps
   docker compose --env-file .env.production -f docker-compose.prod.yml logs -f web caddy
   ```

This example does not set up automated database backups, high availability, or full production monitoring. Before using it with real customers, set up and test backups, monitor the service, load-test it, and arrange a security review.

## Project limitations

- Management accounts are staff accounts; customers do not yet have separate accounts or isolated dashboards.
- Billing, quotas, rate limiting, load balancing, and plugins are not implemented.
- Usage tracking is basic and does not provide production analytics.
- The production Compose setup is for one server, not a highly available cluster.
- A passing test suite does not guarantee production security or reliability.

## License

This project is licensed under the MIT License. See the [LICENSE](./LICENSE) file for the full text.
