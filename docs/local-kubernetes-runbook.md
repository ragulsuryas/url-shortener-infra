# Local Kubernetes runbook

Every command used to build the local cluster, in order. Run them from `~/projects/url-shortener-infra` unless stated.
Tools used: `k3d` (makes the cluster), `kubectl` (looks at it and controls it), `helm` (installs apps).

## 0. Prerequisites
```
docker info --format '{{.NCPU}} CPUs, {{.MemTotal}} bytes of memory'
```
Docker Desktop needs about 12 GB of memory (Settings, Resources). We use 12 GB.

## 1. Create the cluster
```
k3d cluster create urlshort --servers 1 --agents 2 -p "8080:80@loadbalancer" --wait
kubectl config current-context      # k3d-urlshort
kubectl get nodes                   # 3 nodes Ready: 1 control-plane, 2 workers
kubectl get pods -A                 # coredns, traefik, metrics-server, local-path-provisioner Running
```
- `--servers 1` is the control node, `--agents 2` are the workers.
- `-p "8080:80@loadbalancer"` opens port 8080 on the laptop. It is the way in for browsers and k6.

Other cluster commands: `k3d cluster list`, `k3d cluster stop urlshort`, `k3d cluster start urlshort`, `k3d cluster delete urlshort`.

## 2. Namespace
```
kubectl create namespace urlshort
kubectl get namespaces
```

## 3. Build and load the images
The cluster nodes are Docker containers and cannot see images on your laptop, so each image is imported.
```
cd ~/projects/redirect-service && docker build -t redirect-service:local .
k3d image import redirect-service:local -c urlshort
cd ~/projects/link-service && docker build -t link-service:local .
k3d image import link-service:local -c urlshort
docker exec k3d-urlshort-agent-0 crictl images | grep -E "redirect|link"     # check inside a node
```
In the cloud, images come from Artifact Registry instead, and nothing is imported.

## 4. Postgres and Redis
First the passwords, as a Kubernetes Secret (random values, never shown or committed):
```
kubectl create secret generic postgres-secret -n urlshort \
  --from-literal=POSTGRES_PASSWORD="$(openssl rand -hex 16)" \
  --from-literal=LINK_PASSWORD="$(openssl rand -hex 16)" \
  --from-literal=REDIRECT_PASSWORD="$(openssl rand -hex 16)"
```
Then apply the files:
```
kubectl apply -f k8s/platform/postgres.yaml -f k8s/platform/redis.yaml
kubectl get pods,pvc -n urlshort
```
Expected: `postgres-0` and the redis pod `1/1 Running`, and a claim `data-postgres-0` that is `Bound`.
Check the database and users:
```
kubectl exec -n urlshort postgres-0 -- psql -U postgres -c '\du' -c '\l'
kubectl exec -n urlshort deploy/redis -- redis-cli ping      # PONG
```
The init script creates database `link_service` and two users: `link_service` (owner) and `redirect_service` (read only).

## 5. Install the services with Helm
```
cd charts
helm install link-service service -f values/link.yaml -n urlshort
helm install redirect-service service -f values/redirect.yaml -n urlshort
kubectl rollout status deploy/link-service -n urlshort
kubectl rollout status deploy/redirect-service -n urlshort
kubectl get pods -n urlshort -o wide        # see which node each pod is on
```
link-service creates the tables when it starts (Flyway):
```
kubectl exec -n urlshort postgres-0 -- psql -U postgres -d link_service -c '\dt'
```
Change a setting later with `helm upgrade <name> service -f values/<file>.yaml -n urlshort`. Undo with `helm rollback` or remove with `helm uninstall`.

## 6. Test through the ingress
Traefik routes by hostname, so we send the hostname in a header:
```
curl -s -H "Host: api.localhost" localhost:8080/actuator/health
# register, log in, create a link (then use the returned code):
curl -s -o /dev/null -w "%{http_code} -> %{redirect_url}\n" -H "Host: go.localhost" localhost:8080/<code>
```
Expect `302` to the long URL, and `404` for an unknown code.

## 7. Monitoring
```
kubectl apply -f k8s/monitoring/namespace.yaml
kubectl create configmap grafana-dashboards -n monitoring \
  --from-file=overview.json=observability/grafana/dashboards/overview.json
kubectl apply -f k8s/monitoring/prometheus.yaml -f k8s/monitoring/grafana.yaml
```
The service pods carry the annotations `prometheus.io/scrape`, `prometheus.io/path` and `prometheus.io/port` (set in the chart), so Prometheus finds them by itself.
Check what Prometheus sees:
```
kubectl exec -n monitoring deploy/prometheus -- wget -qO- 'localhost:9090/api/v1/targets'
```
Open Grafana (leave the terminal running):
```
kubectl port-forward svc/grafana 3000:3000 -n monitoring
```
then browse to http://localhost:3000.

## 8. Look around
```
kubectl get pods -n urlshort -o wide
kubectl top pods -n urlshort            # CPU and memory per pod
kubectl top nodes
kubectl logs deploy/redirect-service -n urlshort --tail=50
kubectl describe pod <pod> -n urlshort  # why a pod will not start
helm get manifest redirect-service -n urlshort    # the YAML Helm generated
```

## 9. Load test
See [benchmarks.md](benchmarks.md).

## 10. Clean up
```
helm uninstall redirect-service link-service -n urlshort
kubectl delete namespace urlshort monitoring
k3d cluster delete urlshort
```
