# Observability

> Back to the [README](../README.md)

Metrics are collected by Prometheus and drawn by Grafana. The dashboard is a JSON file in this repository.

<p align="center"><img src="diagrams/metrics-pipeline.png" alt="Metrics pipeline" width="900"></p>

<sub>Diagram source: <a href="diagrams/metrics-pipeline.mmd">metrics-pipeline.mmd</a></sub>

### What is measured

| Service | Custom metrics |
|---|---|
| redirect-service | `redirect_cache_lookups_total{result=hit/miss/skipped/error}` · `circuitbreaker_state` (0 closed, 1 half open, 2 open) · `circuitbreaker_failure_rate` · `clicks_published_total` · `clicks_publish_failed_total` |
| link-service | `links_shortened_total{owner}` · `ratelimit_rejected_total{rule}` · `circuitbreaker_state` |
| analytics-service | `clicks_consumed_total{result=new/duplicate/unreadable}` · Kafka consumer lag |
| All | Latency histograms for every endpoint (accurate p50, p95, p99) · JVM heap, GC, threads · database pool · CPU |

Latency histograms have exact bucket edges at 5, 10, 25, 50, 100, 250, 500 ms and 1 s, so a p99 reading around the 50 ms goal is accurate.

### The dashboard

1. **Headline row:** p99, p50, redirects per second, error rate, cache hit ratio, breaker state.
2. **Redirect charts:** latency percentiles with a 50 ms goal line, requests by status, cache results, clicks sent versus dropped.
3. **link-service:** latency and traffic per endpoint, links created, rate limit rejections.
4. **analytics and Kafka:** clicks consumed, consumer lag, stats API latency.
5. **JVM and resources:** heap, GC pauses, CPU, database connections, threads.

### Safe by default
The Prometheus endpoint, tracing, log export and JSON logs are **all off unless an environment variable turns them on**. A normal deployment exposes none of it.

| Variable | Effect |
|---|---|
| `MANAGEMENT_ENDPOINTS=health,prometheus` | Exposes the metrics endpoint |
| `TRACING_SAMPLING=1.0` + `TRACES_EXPORT=true` | Sends traces (Tempo planned) |
| `LOGS_EXPORT=true` | Sends logs (Loki planned) |
| `LOG_FORMAT=logstash` | One JSON object per log line, with trace ids |
