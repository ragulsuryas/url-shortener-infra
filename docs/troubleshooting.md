# Troubleshooting log

Problems we hit while building this, with the cause and the fix.

## k6 warns about "100000 unique time series"
**Cause:** k6 records each request URL as its own metric. With 1M different short codes that creates hundreds of thousands of series, uses lots of memory and slows k6 itself, which adds noise to the latencies.
**Fix:** name the request with a tag, `tags: { name: 'redirect' }`, so all requests share one metric. The first benchmark run was done before this fix (p99 156 ms). After the fix, the same load gave p99 about 11 ms. Do not quote the first run.

## `host.k3d.internal` does not resolve inside pods
**Cause:** k3d did not register that name on this Mac, so a pod cannot reach services running on the laptop by that name.
**Fix:** run Postgres and Redis inside the cluster (`k8s/platform/`). Reaching the laptop from a pod is a local-only quirk, and on cloud VMs all machines share a private network.

## Pods log "Failed to publish metrics to OTLP receiver ... localhost:4318"
**Cause:** the OpenTelemetry starter also turns on a metrics exporter that pushes to `localhost:4318`. Nothing listens there. Requests are not affected, and Prometheus does not use this exporter.
**Fix:** set `MANAGEMENT_OTLP_METRICS_EXPORT_ENABLED=false` (done in `charts/values/*.yaml`). Still to do: make it the default in each service's `application.yml`.

## Prometheus targets return HTTP 406
**Cause:** Prometheus 3 asks for a newer metrics format first, and the services answer in the classic format.
**Fix:** `scrape_protocols: [PrometheusText0.0.4]` in the Prometheus config.

## A metric is missing in Prometheus
Example: `links.created` appeared as `links_total`. **Cause:** Prometheus reserves the `_created` suffix. **Fix:** the counter is named `links.shortened` and shows as `links_shortened_total`.

## Docker restart stopped our data containers
**Cause:** the containers had no restart policy, so they stay stopped after Docker restarts. **Fix:** `docker start url-shortener-redis analytics-kafka analytics-postgres`.

## Port already in use
Grafana uses 3000. If it is busy, use `kubectl port-forward svc/grafana 3001:3000 -n monitoring` and open `localhost:3001`.

## A few requests fail right after `kubectl rollout restart` (open question)
**Seen:** two cold-start runs lost 32 and 40 of about 126,000 requests (0.02 to 0.03%), with some requests hanging up to 14 to 30 seconds, all in the first seconds after a restart.
**Suspected cause (not proven):** the ingress still sent traffic to pods that were shutting down. The usual fix is a `preStop` pause, graceful shutdown in Spring Boot and a longer termination grace period. Not done yet. Until a test shows zero failures during a rolling deploy under load, do not claim zero-downtime deploys.

## Slow tail: p99.9 of 300 to 600 ms
Seen in every run. GC, heap, CPU and database panels do not explain it. Candidates: the laptop shared by k6, Docker and the cluster, the k3d proxy and Traefik. A run at 200 req/s and a run with k6 on a separate machine would tell load effects from environment noise. Not investigated yet.

## `sed -i` fails on macOS with "undefined label"
macOS uses BSD `sed`. Use `python3` or `sed -i ''` for in-place edits.

## `kubectl` talks to the wrong cluster
Always check `kubectl config current-context` before `apply` or `delete`. Ours is `k3d-urlshort`.
