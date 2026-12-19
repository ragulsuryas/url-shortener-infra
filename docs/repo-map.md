# Repo map: url-shortener-infra

This repo holds configuration and documentation. It contains no service code. The services live in their own repos:
`link-service`, `redirect-service`, `analytics-service` and `url-shortener-ui`.

```
url-shortener-infra/
├── README.md                 The front page with diagrams
├── docs/                     All documentation (start at docs/README.md)
│   └── diagrams/             Diagram sources (.mmd, generator script) and rendered images
├── observability/            Prometheus and Grafana in Docker (the original local setup)
│   ├── docker-compose.yml
│   ├── prometheus/prometheus.yml
│   └── grafana/              datasource and dashboard provisioning, and dashboards/overview.json (26 panels)
├── scripts/
│   └── traffic.sh            Sends mixed traffic to local services so Grafana has data
├── k8s/                      Plain Kubernetes YAML, applied with kubectl
│   ├── platform/
│   │   ├── postgres.yaml     ConfigMap (init script), Service, StatefulSet with a 2 GB volume
│   │   └── redis.yaml        Service and Deployment (no disk, cache only)
│   └── monitoring/
│       ├── namespace.yaml
│       ├── prometheus.yaml   Finds pods through Kubernetes and scrapes them
│       └── grafana.yaml      Grafana with the dashboard loaded from a ConfigMap
├── charts/                   Helm
│   ├── service/              One chart used by every service (Deployment, Service, Ingress)
│   │   ├── Chart.yaml
│   │   ├── values.yaml       Defaults
│   │   └── templates/        deployment.yaml, service.yaml, ingress.yaml
│   └── values/
│       ├── link.yaml         Settings for link-service
│       └── redirect.yaml     Settings for redirect-service
└── benchmarks/               Load testing
    ├── seed.sh               Inserts 1M links into the cluster's Postgres and writes codes.txt
    ├── GenerateCodes.java    Computes the short code for each id with the service's own code
    └── k6/redirect.js        The k6 scenario (hot and cold keys, warm-up, thresholds)
```

## How the pieces connect
1. `seed.sh` fills Postgres and writes `codes.txt`.
2. `k6/redirect.js` reads `codes.txt` and sends requests to `localhost:8080`.
3. k3d's load balancer passes them to Traefik, which routes by hostname to the redirect pods (settings in `charts/values/redirect.yaml`).
4. The pods are described by `charts/service/templates/deployment.yaml`, filled in with the values file.
5. Prometheus (`k8s/monitoring/prometheus.yaml`) scrapes each pod because the pod template carries the annotation `prometheus.io/scrape`.
6. Grafana (`k8s/monitoring/grafana.yaml`) shows the dashboard from `observability/grafana/dashboards/overview.json`.

## Files that are generated and not committed
- `benchmarks/codes.txt` (1M lines), `benchmarks/results/`.
- The Kubernetes Secret `postgres-secret`: created with `kubectl create secret`, so passwords never enter Git.
