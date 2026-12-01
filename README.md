# Data Platform API Service

A production-style backend that serves curated warehouse data (customers, orders, daily sales metrics) to internal applications through versioned REST endpoints. It covers the things a real data service needs beyond CRUD: OAuth2 password flow with JWT, role-based access with PII masking, Redis caching that fails open, rate limiting, structured logs with request IDs, Prometheus metrics with a Grafana dashboard, database migrations, a Helm chart for Kubernetes and Terraform for AWS (EKS, RDS, ElastiCache, ECR).

![CI](https://github.com/vishnureddy1922/Data-Platform-API-Service/actions/workflows/ci.yml/badge.svg)

## Architecture

```mermaid
flowchart LR
    C[Client apps<br/>dashboards, services] -->|HTTPS + Bearer JWT| ING[Ingress / ALB]

    subgraph K8s["Kubernetes (EKS)"]
        ING --> SVC[Service]
        SVC --> P1[API pod]
        SVC --> P2[API pod]
        HPA[HPA 2-10 replicas] -.scales.-> P1 & P2
        MIG[Helm pre-upgrade hook<br/>alembic upgrade head]
    end

    P1 & P2 -->|SQLAlchemy pool| PG[(RDS PostgreSQL<br/>curated tables)]
    P1 & P2 -->|cache + rate limit counters| R[(ElastiCache Redis)]
    MIG --> PG

    PROM[Prometheus] -->|scrape /metrics| P1 & P2
    PROM --> GRAF[Grafana dashboard]

    WH[Warehouse pipelines<br/>dbt / Spark] -->|load curated tables| PG
    WH -->|POST /admin/cache/invalidate| SVC
```

### Request flow

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant R as Redis
    participant D as Postgres

    U->>A: POST /api/v1/auth/token (email, password)
    A->>D: look up user, verify bcrypt hash
    A-->>U: JWT (sub, role, exp)
    U->>A: GET /api/v1/metrics/summary (Bearer JWT)
    A->>A: verify signature, expiry, role
    A->>R: GET daily_sales:summary:...
    alt cache hit
        R-->>A: JSON
    else miss or Redis down
        A->>D: aggregate query
        A->>R: SET with TTL (best effort)
    end
    A-->>U: 200 JSON + X-Request-ID
```

## Features

| Area | Implementation |
| --- | --- |
| API | FastAPI, Pydantic v2 models, versioned under `/api/v1`, OpenAPI docs at `/docs` |
| Auth | OAuth2 password flow, bcrypt hashing, short-lived HS256 JWTs with issuer and expiry checks |
| Authorization | Roles: **viewer** (metrics only), **analyst** (customers and orders, emails masked), **admin** (everything plus user management) |
| Data access | SQLAlchemy 2.0, connection pooling with pre-ping, filters, search, offset pagination with totals |
| Caching | Redis JSON cache with TTL, invalidation endpoint for pipelines, fails open if Redis is down |
| Protection | slowapi rate limits (stricter on login), Redis backed so limits hold across replicas, input validation, security headers |
| Observability | JSON logs with request IDs, Prometheus metrics (latency histograms, cache hit ratio), Grafana dashboard, liveness and readiness probes |
| Migrations | Alembic, run by a Helm pre-install/pre-upgrade hook |
| Delivery | Multi-stage non-root Docker image, Helm chart (HPA, PDB, zone spread, read-only root filesystem), Terraform for EKS, RDS, ElastiCache, ECR and Secrets Manager |
| CI | Ruff, 35 pytest tests with coverage gate, migrations tested on real Postgres, Helm lint, Terraform validate, Trivy image scan |

## Endpoints

| Method | Path | Roles |
| --- | --- | --- |
| POST | `/api/v1/auth/token` | public (rate limited) |
| GET | `/api/v1/auth/me` | any |
| GET | `/api/v1/metrics/daily-sales?start=&end=&country=` | viewer, analyst, admin |
| GET | `/api/v1/metrics/summary?start=&end=&top=` | viewer, analyst, admin |
| GET | `/api/v1/customers?country=&tier=&q=&limit=&offset=` | analyst, admin |
| GET | `/api/v1/customers/{id}` | analyst, admin |
| GET | `/api/v1/customers/{id}/orders?start=&end=` | analyst, admin |
| GET / POST | `/api/v1/admin/users` | admin |
| PATCH | `/api/v1/admin/users/{id}/deactivate` | admin |
| POST | `/api/v1/admin/cache/invalidate` | admin |
| GET | `/health/live`, `/health/ready`, `/metrics` | public (internal) |

## Run locally

```bash
git clone https://github.com/vishnureddy1922/Data-Platform-API-Service.git
cd Data-Platform-API-Service
make up
```

This starts Postgres, Redis, runs migrations, seeds demo data and starts the API, Prometheus and Grafana.

- API docs: http://localhost:8000/docs
- Grafana: http://localhost:3000 (dashboard "Data Platform API")
- Prometheus: http://localhost:9090

Try it:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/token \
  -d "username=analyst@example.com&password=Analyst!234567" | jq -r .access_token)

curl -s "localhost:8000/api/v1/metrics/summary" -H "Authorization: Bearer $TOKEN" | jq
curl -s "localhost:8000/api/v1/customers?tier=gold&limit=5" -H "Authorization: Bearer $TOKEN" | jq
```

Demo users (from `scripts/seed.py`, change them anywhere that is not your laptop):

| Email | Password | Role |
| --- | --- | --- |
| admin@example.com | Admin!2345678 | admin |
| analyst@example.com | Analyst!234567 | analyst |
| viewer@example.com | Viewer!2345678 | viewer |

### Tests

```bash
python -m venv .venv && source .venv/bin/activate
make setup
make cov
```

Tests run against in-memory SQLite with Redis and rate limits disabled. CI additionally applies the migrations to a real Postgres service container.

## Deploy to AWS

```bash
cd terraform
terraform init && terraform apply          # VPC, EKS, RDS, ElastiCache, ECR, Secrets Manager

aws eks update-kubeconfig --name $(terraform output -raw cluster_name)

# Build and push the image
REPO=$(terraform output -raw ecr_repository_url)
docker build -t $REPO:1.0.0 .. && docker push $REPO:1.0.0

# Sync the Secrets Manager secret into the cluster (External Secrets), then:
helm upgrade --install api ../deploy/helm/data-platform-api \
  --set image.repository=$REPO --set image.tag=1.0.0 \
  --set existingSecret=data-platform-api --set ingress.enabled=true
```

## Project layout

```
app/
├── api/
│   ├── deps.py              # current user, role checks
│   └── routes/              # auth, customers, metrics, admin, health
├── core/                    # settings, security, logging, rate limiting
├── db/                      # engine, session
├── services/                # cache, PII masking
├── models.py                # ORM models
├── schemas.py               # Pydantic request/response models
└── main.py                  # app factory, middleware
alembic/                     # migrations
deploy/helm/                 # Helm chart
monitoring/                  # Prometheus config, Grafana provisioning and dashboard
terraform/                   # AWS infrastructure
scripts/seed.py              # demo data
tests/
```

## Design notes

- **Fail open on cache.** Redis outages degrade latency, not availability. Readiness only depends on the database.
- **One worker per container.** Keeps Prometheus counters correct without multiprocess mode. Horizontal scaling is the HPA's job.
- **PII by role.** Analysts get masked emails. Only admins see raw PII, which keeps most consumers out of scope for audits.
- **Migrations as a hook.** Schema changes run once per release before new pods start, never from inside the app.

## License

MIT
