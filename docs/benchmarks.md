# Benchmarks

> **Setup for every number on this page: a local k3d Kubernetes cluster on one laptop** (Intel Mac, 16 CPUs and 12 GB given to Docker).
> The load generator (k6), the cluster, Postgres and Redis all share that one machine. These are not production-hardware results.
> The goal was p99 under 50 ms. Where a run did not meet it, the table says so.

## What is under test
| Item | Value |
|---|---|
| Cluster | k3d, k3s v1.35.5: 1 control node, 2 workers |
| redirect-service | 2 pods. Request 250m CPU and 384 Mi, memory limit 512 Mi, no CPU limit. Image: Java 21 JRE (alpine), `-XX:MaxRAMPercentage=75 -XX:+UseSerialGC` |
| link-service | 1 pod |
| Postgres 16 | One pod with a 2 GB volume. 1,000,000 links seeded |
| Redis 7 | One pod, no persistence, 200 MB max memory, `allkeys-lru` |
| Kafka | **Off.** `KAFKA_ENABLED=false`, so numbers exclude click publishing |
| Entry path | k6, then `localhost:8080` (k3d proxy), then Traefik, then a redirect pod |
| Metrics | Prometheus and Grafana in the cluster |

## How the test works
Script: `benchmarks/k6/redirect.js`. Setup: `benchmarks/seed.sh`.
1. `seed.sh` inserts 1,000,000 links (ids 1 to 1M) and writes their short codes to `codes.txt`, computed with the service's own code, so every code is real.
2. k6 uses a **constant arrival rate** (an "open" model): it starts N requests per second whether or not the service keeps up. Slowness appears as latency, like real users arriving. The alternative, a fixed number of users who wait for each reply, hides slowness because slow replies make the test send fewer requests.
3. Two phases: a **warm-up** at a quarter of the rate (30 s by default) so the JVM compiles code and the cache fills, then the **measure** phase at the full rate. Only the measure phase is judged.
4. **Hot keys:** a few links get most of the traffic (index `N^u`, `u` random in [0,1)), like real popularity. Mostly cache hits.
   **Cold keys:** all 1M links equally likely, so most requests miss the cache and read Postgres.
5. Redirects are not followed (`redirects: 0`), so only the redirect service is timed. A pass means status 302.
6. Pass rules: fewer than 0.1% failures, and p99 under 50 ms in the measure phase.

Run:
```
cd benchmarks
./seed.sh 1000000
k6 run -e MODE=hot  -e RATE=1000 -e DURATION=2m k6/redirect.js
k6 run -e MODE=cold -e RATE=1000 -e DURATION=2m k6/redirect.js
```
Options: `MODE` (hot or cold), `RATE`, `DURATION`, `WARMUP`.

## Results so far (hot keys, 1,000 requests per second, 2 minutes measured)
All latencies are k6's measure-phase values, which include the k3d proxy and Traefik.

| Run | p50 | p95 | p99 | p99.9 | max | Failed | Notes |
|---|---|---|---|---|---|---|---|
| 1. First run, original script | 3.6 ms | 9.4 ms | **156 ms** (goal missed) | 733 ms | 2.12 s | 0 of 126,168 | **Flawed:** k6 was recording 400k metric series, which loaded k6 itself. Do not quote |
| 2. Fixed script, warm pods | 2.6 ms | 6.2 ms | **11.0 ms** | 308 ms | 597 ms | 0 of 127,084 | Goal met. 417 requests dropped by k6 (0.3%) |
| 3. Cold start (pods restarted, Redis flushed) | 2.7 ms | 6.9 ms | **13.1 ms** | 513 ms | 609 ms | 32 of 126,646 (0.02%) | Some failures in the first seconds after the restart |
| 4. Cold start, repeated | 4.7 ms | 8.8 ms | **23.9 ms** | 528 ms | 651 ms | 40 of 126,675 (0.03%) | Whole-run max was 14.3 s: hung requests right after the restart |

### What these runs show
- A warm cluster handled **about 1,000 requests per second with p99 around 11 ms and no errors**. That passes the 50 ms goal on this setup.
- Cold start cost a few ms at p99 (11, then 13 and 24 ms). The first run's 156 ms came from the test tool, not from the service or a cold start.
- Run 1 is kept here only as a lesson: a load generator that is too heavy distorts the results.

### Known and unexplained
- **Slow tail:** about 1 request in 1,000 takes 300 to 600 ms in every run. GC pauses (at most 11 ms per second), heap, CPU and database connections do not explain it. It may be the laptop sharing CPU between k6, Docker and the cluster, or the ingress hops. A lower-rate run (200 per second) and a run with k6 on a separate machine would show which.
- **Failures right after a restart:** a few dozen requests fail or hang in the first seconds after `kubectl rollout restart`. Suspected: traffic still sent to pods that are shutting down. Unproven. See [troubleshooting.md](troubleshooting.md).
- One run each. Repeat and report ranges before quoting a single figure.

## More scenarios (all on the same local k3d setup, measure phase)

| Scenario | Rate | p50 | p95 | p99 | p99.9 | Failed | Notes |
|---|---|---|---|---|---|---|---|
| Cold keys, run A | 1,000/s | 4.8 ms | 8.2 ms | 146 ms | 531 ms | 0 of 126,329 | Goal missed |
| Cold keys, run B (Redis partly warm from run A) | 1,000/s | 3.1 ms | 6.5 ms | 27 ms | 380 ms | 0 of 126,557 | Goal met, but not a clean cold run |
| Cold keys, run C (Redis flushed first) | 1,000/s | 2.5 ms | 6.2 ms | 223 ms | 379 ms | 0 of 126,437 | Goal missed |
| Hot keys, higher load | 3,000/s | 7.1 ms | 118 ms | 512 ms | 974 ms | 0 of 378,078 | Goal missed. k6 dropped 4,424 iterations (about 1.2%), so the load generator also fell behind |
| Hot keys, **Redis stopped** for part of the run | 1,000/s | 3.0 ms | 6.7 ms | 13.2 ms | 204 ms | **0 of 187,445** | 3 minutes measured. Breaker went OPEN on both pods |

### What these show
- **Cold keys:** the typical request stays fast (p50 2.5 to 4.8 ms, p95 6 to 8 ms) with no errors, but p99 swung between 27 and 223 ms across three runs and missed the goal in two of them. The database path has a heavier tail than the cached path. Cause not investigated. Candidates: Postgres reading random pages that are not in memory yet, and the laptop sharing CPU.
- **3,000 requests per second:** no errors, but latency climbs steeply from p90 upward. On this setup the limit lies somewhere between 1,000 and 3,000 requests per second. The bottleneck was not identified (threads, CPU, Redis or the load generator itself).
- **Redis stopped:** redirects kept working with **zero failed requests**. Prometheus confirms the breaker reached OPEN on both redirect pods, about 141,600 cache lookups skipped Redis (served from Postgres) and only about 420 Redis calls failed before the breaker tripped. p99 stayed at 13 ms over the run. Caveat: this was hot keys, so the database served a small set of frequently read rows that stay in its memory. Redis down with cold keys was not tested.

## Not run
- Pod killed during load, a low-rate (200/s) run, a break-point search between 1,000 and 3,000/s, and a rolling deploy under load.
- Kafka enabled, analytics deployed, and anything on a cloud environment.

## How to quote these on a resume
Only measured numbers, with the setup: "k6 on a local k3d cluster, p99 of about 11 ms at 1,000 requests per second, 0% errors (warm)". Not "production" and not "handles millions".

## A cloud run later
The same charts and scripts can run on cloud VMs with k6 on a separate machine. Results will differ, and each table should say which setup it came from.
