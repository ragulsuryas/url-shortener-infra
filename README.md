<div align="center">

# 🔗 URL Shortener

### A small distributed system that keeps redirecting when its parts fail

Three services · Kafka event pipeline · Redis cache with circuit breaker · Prometheus and Grafana

[**Architecture**](docs/architecture.md) &nbsp;·&nbsp; [**Failure behaviour**](docs/failure-modes.md) &nbsp;·&nbsp; [**Trade-offs**](docs/trade-offs.md) &nbsp;·&nbsp; [**Observability**](docs/observability.md)

</div>

<br>

<table align="center">
  <tr>
    <td align="center"><b>3</b><br><sub>services</sub></td>
    <td align="center"><b>196</b><br><sub>automated tests<br>(real Postgres, Redis, Kafka)</sub></td>
    <td align="center"><b>26</b><br><sub>dashboard panels<br>as code</sub></td>
    <td align="center"><b>&lt; 50 ms</b><br><sub>redirect p99 goal<br>(not yet measured)</sub></td>
    <td align="center"><b>0 → 2</b><br><sub>Cloud Run instances<br>per service</sub></td>
  </tr>
</table>

<br>

## Architecture

<p align="center"><img src="docs/diagrams/cloud-architecture.png" alt="Deployment architecture" width="100%"></p>

<sub>Vector version: <a href="docs/diagrams/cloud-architecture.svg">cloud-architecture.svg</a> &nbsp;·&nbsp; logical view and the inside of each service: <a href="docs/architecture.md">docs/architecture.md</a></sub>

**How to read it.** The red tile, `redirect-service`, takes almost all the traffic. Everything it talks to can fail **without taking a redirect down**:
Redis falls back to the database, and the dotted click event to Kafka is fire and forget. If Kafka is dead, a click is dropped and counted, and the redirect is still answered.

<br>

## How it works

<details open>
<summary><b>🔴 Redirect</b> &nbsp;·&nbsp; the hot path</summary>

<br>

1. The browser asks `go.` for `/Ab3dE9x`.
2. The code is decoded and unshuffled back to a numeric id.
3. Redis is asked first (500 ms limit). On a miss, or if Redis is down, one primary key lookup hits PostgreSQL.
4. The answer is `302`, `404` (unknown) or `410` (expired).
5. **After** answering, a click event is sent to Kafka. It is never awaited.

<p align="center"><img src="docs/diagrams/redirect-flow.png" alt="Redirect sequence" width="80%"></p>

</details>

<details>
<summary><b>🟡 Click to dashboard</b> &nbsp;·&nbsp; the event pipeline</summary>

<br>

1. The click event (id, code, time, referrer) goes to the Kafka topic `clicks`, keyed by code so one link stays in one partition.
2. analytics-service reads it as part of the consumer group `analytics`.
3. It inserts the row with `ON CONFLICT (event_id) DO NOTHING`, so a redelivered message is harmless.
4. If the database is down, it retries with waits from 1 s to 30 s and never skips the message.
5. The owner opens the stats. link-service checks ownership, then asks analytics with an internal key.

<p align="center"><img src="docs/diagrams/click-flow.png" alt="Click event sequence" width="80%"></p>

</details>

<details>
<summary><b>🔵 Create a link</b> &nbsp;·&nbsp; accounts and rate limits</summary>

<br>

1. The request passes a rate limit: 10 per hour per IP when anonymous, 100 per hour per user when signed in.
2. The URL is validated, and anonymous links get an expiry of at most 30 days.
3. The row is saved and PostgreSQL assigns a numeric id.
4. The id is shuffled and turned into a 7 character code. Nobody can walk through `1, 2, 3...` and read other people's links.

<p align="center"><img src="docs/diagrams/create-flow.png" alt="Create link sequence" width="80%"></p>

</details>

<br>

## What makes it interesting

| | |
|---|---|
| 🛡️ **Survives failure** | Redis, Kafka or analytics can be down and redirects keep working. Every case has an automated test |
| 🔀 **Unguessable codes** | Ids are scrambled with a Feistel network: no collisions, no lookup table, no enumeration |
| 📨 **Safe event pipeline** | Kafka is at-least-once and the database ignores duplicates, so a click is counted once |
| 📊 **Observable** | Grafana dashboard kept as code: p50, p95, p99, cache hit ratio, breaker state, consumer lag |
| ⚖️ **Honest trade-offs** | Each decision lists its cost and what would change it. Known limits are written down |

<br>

## What happens when something fails

| Failure | What the user sees | What protects it |
|---|---|---|
| 🧠 **Redis down** | Redirects still work, slightly slower | Circuit breaker, 500 ms timeout, database fallback |
| 📨 **Kafka down** | Redirects work, a few clicks are missing | Async send, 200 ms cap, drop and count |
| 📈 **analytics-service down** | Stats say "unavailable". Everything else works | 2 s timeout, 503 answer, Kafka keeps the events |
| 🗃️ **Analytics database down** | Stats go stale, then catch up | Retry with back off, no message skipped |
| ♻️ **Duplicate Kafka message** | Nothing | `event_id` primary key |
| 🗄️ **PostgreSQL down** | Cached links work for up to 5 minutes, then errors | Cache lifetime. The one failure that is not hidden |

Full table and decision flow: [docs/failure-modes.md](docs/failure-modes.md)

<br>

## Key decisions

| Decision | Why | What it costs |
|---|---|---|
| **Three services** | Redirects scale and fail apart from everything else | More to run. One service would be simpler |
| **Kafka for clicks** | Durable, replayable, more consumers can be added | A broker that never scales to zero |
| **Drop clicks, never block** | Redirect speed does not depend on Kafka | Click counts are approximate |
| **302, not 301** | Every click reaches us and deletes take effect | More redirect traffic |
| **Scrambled codes** | Not enumerable | A secret that can never change |
| **Rate limit fails open** | A Redis outage is not a create outage | No limit during the outage |
| **Cloud Run now, GKE later** | Near zero cost while idle | Cold starts, so no p99 promise yet |

Alternatives and "what would change this": [docs/trade-offs.md](docs/trade-offs.md)

<br>

## Services

| Service | Job | Scales on | If it is down |
|---|---|---|---|
| **redirect-service** | Code to redirect | Requests | The product is down |
| **link-service** | Accounts, create, list, delete, stats | Requests (low) | No new links. Old ones still redirect |
| **analytics-service** | Count clicks, answer stats | Kafka lag | Redirects unaffected |

<br>

## Tech stack

| Layer | Choice |
|---|---|
| Language and framework | Java 21, Spring Boot 4.2, Maven |
| Data | PostgreSQL (Neon), Flyway migrations, JdbcClient |
| Cache and rate limits | Redis (Upstash), Resilience4j circuit breaker |
| Events | Apache Kafka, idempotent consumer |
| Security | Spring Security, JWT, Secret Manager, Workload Identity Federation |
| Observability | Micrometer, Prometheus, Grafana, OpenTelemetry (Tempo and Loki next) |
| Delivery | Docker, GitHub Actions, Google Cloud Run. Terraform, Helm and GKE planned |
| Tests | JUnit, Testcontainers with real PostgreSQL, Redis and Kafka |
| Web UI | React and Vite |

<br>

## Try it locally

```bash
# 1. dependencies (PostgreSQL, Kafka, Kafka UI) from the analytics-service folder
docker compose up -d

# 2. each service, with metrics switched on
MANAGEMENT_ENDPOINTS=health,prometheus ./mvnw spring-boot:run

# 3. monitoring (from this repo)
cd observability && docker compose up -d

# 4. make the graphs move
scripts/traffic.sh 60
```

Then open **http://localhost:3000/d/url-shortener-overview**.

Break something and watch the dashboard react:

```bash
docker stop url-shortener-redis    # breaker turns OPEN, redirects keep working
docker stop analytics-kafka        # "dropped" clicks rise, redirect p99 stays flat
```

<br>

## Status

| | |
|---|---|
| ✅ **Built and deployed** | link-service, redirect-service, web UI (Cloud Run, Neon Postgres, Upstash Redis) |
| ✅ **Built, runs locally** | analytics-service and the Kafka pipeline, Prometheus and Grafana |
| ✅ **Local Kubernetes** | k3d cluster (1 control node, 2 workers), Helm chart, in-cluster Prometheus and Grafana, k6 load tests |
| 🛠️ **Next** | Tracing and logs (Tempo, Loki), alert rules, rolling-deploy test, cloud benchmark |
| 📋 **Planned** | Terraform, GKE or k3s on cloud VMs, decision records |

### Load test results (local k3d cluster on one laptop, k6 on the same machine)
| Scenario | Result |
|---|---|
| Hot keys, 1,000 req/s | p50 2.6 ms, p95 6.2 ms, **p99 11 ms**, 0 errors |
| Redis stopped mid-run, 1,000 req/s | **0 failed requests**, p99 13 ms, circuit breaker opened |
| Cold keys, 1,000 req/s (three runs) | p50 2.5 to 4.8 ms, p99 between 27 and 223 ms, 0 errors |
| Hot keys, 3,000 req/s | 0 errors, but p99 about 510 ms: past this setup's limit |

Full method, every run and the open questions are in [docs/benchmarks.md](docs/benchmarks.md). Kafka was off during these runs.

> **Known limits.** Benchmarks come from one laptop, not production hardware. The p99 goal of 50 ms was met on the cached path at 1,000 req/s and missed on the database path and at 3,000 req/s.
> A slow tail (about 1 request in 1,000 above 300 ms) and a few failed requests right after a pod restart are not yet explained.
> Click counts are approximate. A deleted link can keep redirecting for up to 5 minutes (cache). Analytics and Kafka are not in the cloud yet.

<br>

## Documentation

Start at the [documentation index](docs/README.md): architecture, trade-offs, failure modes, the local Kubernetes runbook, metrics, benchmarks, troubleshooting and interview questions.

## Repositories

| Repository | Contents |
|---|---|
| `link-service` | Accounts, create, list, delete, stats proxy |
| `redirect-service` | Cached, circuit-broken redirect path and click publisher |
| `analytics-service` | Kafka consumer, stats API |
| `url-shortener-ui` | React web UI |
| `url-shortener-infra` | This repo: docs, diagrams, monitoring, later load tests, Terraform, Helm |

The services share no code. They share only contracts: the click event, the `links` table, and the code shuffle (the same class in two services, guarded by a test with fixed example codes).
