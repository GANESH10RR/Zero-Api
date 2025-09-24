# ZeroApi - API-Gateway-Service  

## Project Overview

This project is a **multi-tenant API-Gateway-as-a-Service** built entirely using **Django**. It integrates a **custom load balancer**, **gateway routing**, **authentication/authorization**, **tenant-specific plugins**, **observability**, and **billing/quota management**, all in a single SaaS-ready platform.

Unlike traditional API gateway solutions, this is **fully custom-built** with a focus on multi-tenant isolation, developer experience, and edge-aware routing.

---

## Key Features

* **Multi-Tenant**: Each tenant has isolated API configurations, plugins, and usage metrics.
* **Load Balancer**: Distributes traffic across multiple gateway nodes.
* **API Gateway**: Routes requests to tenant backends with plugin execution.
* **Authentication**: Supports JWT, API Keys, OAuth2 with fine-grained policies.
* **Plugin Architecture**: Rate-limiting, logging, caching, request/response transformation.
* **Observability**: Metrics, logs, traces with per-tenant dashboards.
* **Billing & Quotas**: Tracks usage, enforces subscription limits, generates invoices.
* **Developer Portal**: UI for tenants to manage APIs, plugins, and monitoring.
* **Admin API**: REST API and Django admin for backend management.
* **Edge Routing**: Low-latency routing based on region or tenant preference.

---

## Architecture

### Deployment View

```mermaid
flowchart TB
  subgraph Clients
    C1[Tenant A]
    C2[Tenant B]
    C3[Tenant C]
  end

  subgraph Ingress
    LB[Custom Load Balancer]
  end

  subgraph APIService
    subgraph DataPlane[Gateway Proxy Nodes]
      DP1[Proxy Node 1]
      DP2[Proxy Node 2]
      Plugins[Plugins: Auth, Rate Limit, Logging, Transform]
    end

    subgraph ControlPlane[Management Layer]
      AdminAPI[Django Admin + REST API]
      Portal[Developer Portal / UI]
      ConfigStore[(Django PostgreSQL DB)]
    end

    subgraph Observability
      Metrics[Prometheus/Grafana]
      Logs[ELK / Loki]
      Traces[Jaeger / Zipkin]
    end

    subgraph Billing
      UsageMetering[Django-based Usage Tracker]
      BillingEngine[Django Billing Service]
    end
  end

  subgraph BackendServices[Tenant Backends]
    U[User Service]
    P[Payment Service]
    I[Inventory Service]
    N[Notification Service]
  end

  %% Connections
  C1 --> LB
  C2 --> LB
  C3 --> LB
  LB --> DP1
  LB --> DP2
  DP1 --> Plugins --> BackendServices
  DP2 --> Plugins --> BackendServices
  AdminAPI --> ConfigStore
  Portal --> AdminAPI
  DP1 --> ConfigStore
  DP2 --> ConfigStore
  DP1 --> Metrics
  DP1 --> Logs
  DP1 --> Traces
  DP2 --> Metrics
  DP2 --> Logs
  DP2 --> Traces
  UsageMetering --> BillingEngine
  DP1 --> UsageMetering
  DP2 --> UsageMetering
```

### Sequence Flow

```mermaid
sequenceDiagram
    participant Client
    participant LB as Load Balancer
    participant DP as Gateway Proxy
    participant Plugin as Plugins
    participant Backend
    participant Auth as Django Auth Service
    participant Observ as Observability
    participant Billing

    Client->>LB: Send API Request
    LB->>DP: Forward Request
    DP->>Auth: Validate JWT / API Key / OAuth
    Auth-->>DP: Auth Success/Failure
    DP->>Plugin: Apply Plugins (Rate-limit, Transform, Logging)
    DP->>Backend: Forward to Tenant Backend
    Backend-->>DP: Response
    DP->>Observ: Log Metrics / Traces
    DP->>Billing: Update Usage / Quota
    DP-->>Client: Return Response
```

---

## Components Description

### Load Balancer

* Routes requests to available gateway proxy nodes.
* Supports round-robin, least-connections, or region-based routing.

### Gateway Proxy Nodes

* Stateless Django services handling routing, plugin execution, and tenant-specific logic.
* Executes authentication, rate-limiting, logging, and request/response transformations.

### Control Plane

* Django Admin + REST API for tenant management.
* Stores configurations for plugins, routes, and authentication credentials.
* Exposes APIs for developer portal to manage APIs and view metrics.

### Observability

* Tracks metrics, logs, and distributed traces.
* Provides dashboards for tenant-specific monitoring and debugging.

### Billing & Usage

* Tracks requests, plugin usage, and bandwidth per tenant.
* Enforces quotas and subscription tiers.
* Generates usage and billing reports automatically.

---

## Tech Stack

* **Backend**: Django + Django REST Framework
* **Authentication**: JWT, API Keys, OAuth2
* **Database**: PostgreSQL (tenant configs), Redis (rate-limiting & caching)
* **Observability**: Prometheus/Grafana, ELK/Loki, Jaeger
* **Frontend Portal**: React / Next.js
* **Deployment**: Docker Compose (dev), Kubernetes (prod)
* **Load Balancer**: Custom Python/Django or NGINX

---

## Getting Started

```bash
# Clone the repository
git clone https://github.com/shashaaankkkkk/AGaaS-API-Gateway-as-a-Service/new/main?filename=README.md
cd AGaaS-API-Gateway-as-a-Service

# Install dependencies
pip install -r requirements.txt

# Configure PostgreSQL and Redis in settings.py

# Apply migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Run development server
python manage.py runserver
```

* Django Admin: `/admin`
* Developer Portal: `/portal`

---

## Future Enhancements

* WASM-based sandbox plugins for high-performance tenant logic.
* AI-assisted anomaly detection and security alerts.
* Auto-scaling gateway proxy nodes per tenant load.
* API testing and fuzzing tools for tenants.
* Multi-cloud deployment and disaster recovery.

---

## License

This project is licensed under the MIT License.

---
