# Metrics and the Grafana dashboard

Every service exposes metrics at `/actuator/prometheus`. Prometheus reads them every 5 seconds, and Grafana draws them.
Dashboard file: `observability/grafana/dashboards/overview.json` (uid `url-shortener-overview`, 26 panels, as code).

## How to read a latency percentile
- **p50** (median): half of the requests are faster than this.
- **p95 / p99**: 95% / 99% of requests are faster. p99 is the slow tail that 1 user in 100 feels.
- **p99.9**: the slowest 1 in 1000. Rare, but visible at high volume.
- Averages hide the tail, so we report percentiles.
- Percentiles come from histogram buckets (5 ms, 10 ms, 25 ms, 50 ms, 100 ms, 250 ms, 500 ms, 1 s). They are accurate to the bucket edges, which is why the 50 ms goal has its own bucket.

## Custom metrics we wrote
| Metric | Labels | Meaning |
|---|---|---|
| `redirect_cache_lookups_total` | `result` = hit, miss, skipped, error | Redis cache outcomes. `skipped` means the breaker was open |
| `circuitbreaker_state` | | 0 closed, 1 half-open, 2 open. Closed is healthy. The breaker leaves OPEN only when a request arrives after the 10 s wait, so with no traffic it can keep showing OPEN |
| `circuitbreaker_failure_rate` | | Share of recent Redis calls that failed |
| `clicks_published_total` | | Click events handed to Kafka |
| `clicks_publish_failed_total` | | Clicks dropped because Kafka did not answer in time (accepted trade-off) |
| `links_shortened_total` | `owner` = anonymous, user | Links created |
| `ratelimit_rejected_total` | `rule` | Requests refused by a rate limit |
| `clicks_consumed_total` | `result` = new, duplicate, unreadable | What the analytics consumer did with each event |

Standard metrics also used: `http_server_requests_seconds_*` (latency histogram and count by `uri` and `status`), `jvm_*`, `process_cpu_usage`, `hikaricp_connections_*`, and Kafka consumer lag.
Every metric carries the label `application` (the service name), which is how one dashboard covers all services.

## The dashboard, panel by panel
### Redirect path: the numbers that matter
| Panel | What it tells you | Healthy looks like |
|---|---|---|
| Redirect p99 latency | The tail latency over the last minute | Under 50 ms (our goal) |
| Redirect p50 latency | The typical request | A few ms |
| Redirects per second | Traffic | Matches the load you send |
| Redirect error rate | Share of 5xx responses | 0% |
| Cache hit ratio | Hits as a share of lookups. Rises as the cache fills | High (90%+) once warm. Low right after a restart |
| Redis circuit breaker | CLOSED, OPEN or HALF-OPEN | CLOSED |
| Redirect latency: p50, p95, p99 | The three over time. A red line marks 50 ms | Flat and low |
| Redirects per second, by status | 302 found, 404 unknown code, 410 expired | Mostly 302 |
| Cache lookups, by result | hit, miss, skipped, error | Misses high at start, then fall |
| Click events: sent vs dropped | Kafka health from the redirect side | Empty when Kafka is off |

### link-service
Latency p99 by endpoint, requests per second by endpoint and status, links shortened per second (anonymous or user), rate-limit rejections.

### analytics-service and Kafka
Clicks consumed per second (new, duplicate, unreadable), Kafka consumer lag (events waiting), stats API p99.
These stay empty unless Kafka and analytics are running.

### JVM and resources, all services
| Panel | Reading it |
|---|---|
| Heap used | Memory the Java objects use. A saw-tooth is normal: it grows, then garbage collection drops it |
| GC pause time per second | Time per second the app was paused to clean memory. Over about 50 ms per second would be a concern |
| CPU usage | Share of the CPU the process uses |
| Database connections in use | Connections busy right now. Near the pool size means requests wait for the database |
| Live threads | Tomcat's request threads grow with concurrency. The default maximum is 200 |

## What we saw in our local runs
- GC pauses stayed at or below about 11 ms per second, heap stayed at 60 to 160 MiB (of about 384 MiB), CPU peaks around 17%, and database connections in use were at most 1 (the cache absorbs reads).
- Live threads reached about 200 during the first run. That is Tomcat's default maximum, so requests were queueing then. In later runs the count stayed lower.
- So the occasional slow request (p99.9 in the hundreds of milliseconds) is **not** explained by GC, heap or CPU. It is still an open question. See [benchmarks.md](benchmarks.md).

## Stat tiles show the latest moment
The big tiles show the last value in the window, so after a test ends they show an idle service (for example 0 req/s). Read the graphs for the test period instead.

## Why metrics are off by default
`/actuator/prometheus` exposes internals, so on the public internet only `/actuator/health` is exposed. Locally and in the cluster set `MANAGEMENT_ENDPOINTS=health,prometheus`.

## The tracing and logging switches (all off by default)
`TRACING_SAMPLING`, `TRACES_EXPORT`, `LOGS_EXPORT`, `LOG_FORMAT=logstash` for JSON logs. There is no Tempo or Loki stack yet, so traces and logs are not collected.
