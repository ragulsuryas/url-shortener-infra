# What runs where

Be exact about this in interviews. Anything not in the "deployed" column is **not** deployed.

## Production (live on Google Cloud Run, region asia-southeast1)
| Piece | Where | Notes |
|---|---|---|
| link-service | Cloud Run | Custom domain `api.<domain>`, deployed by GitHub Actions |
| redirect-service | Cloud Run | Custom domain `go.<domain>`, deployed by GitHub Actions |
| UI | Cloud Run | Custom domain `app.<domain>` |
| Postgres | Neon (managed, outside GCP) | One database, link-service writes, redirect-service reads |
| Redis | Upstash (managed, outside GCP) | The redirect cache and rate limiting |
| Secrets | Google Secret Manager | Database passwords, JWT key, Redis password, code-shuffle key |
| CI/CD | GitHub Actions with Workload Identity Federation | No long-lived keys stored |
| Images | Artifact Registry | One repository, `url-shortener` |

Scale: 0 to 2 instances per service, scale to zero when idle.

## Not in production
| Piece | Status |
|---|---|
| analytics-service and Kafka | Built and tested, **not deployed**. Redirects in production run with the Kafka publisher off |
| Kubernetes | **Not used in production.** Local only |
| Prometheus and Grafana | **Not in production.** Cloud Run's own metrics tab is the only production monitoring |
| Load test results | Local only |

## Local (your laptop)
| Piece | How it runs |
|---|---|
| k3d cluster `urlshort` | 1 control node and 2 workers, as Docker containers (k3s v1.35.5) |
| Namespace `urlshort` | link-service (1 pod), redirect-service (2 pods), Postgres (StatefulSet), Redis |
| Namespace `monitoring` | Prometheus and Grafana, opened with `kubectl port-forward` |
| Entry point | `localhost:8080` (k3d load balancer, then Traefik, which routes by hostname) |
| Docker-only stack | Kafka, analytics-service and Postgres in Docker, used to develop and test analytics |
| k6 | Runs on the laptop and sends load to `localhost:8080` |

## What this means for numbers
Benchmark results come from the **local k3d cluster on one laptop**. k6, the cluster and the databases all share the same machine. State that wherever a number is quoted.

## What production would look like if we went further
- GKE (managed Kubernetes) or Cloud Run, with managed Postgres and Redis outside the cluster.
- Managed Kafka and an always-on analytics consumer.
- A pipeline that runs `helm upgrade`, remote Terraform state, a secrets manager synced into the cluster.
