# url-shortener-infra

Everything that is not a service: monitoring today, later the load tests, Terraform, Helm and the architecture docs.

## Local monitoring

Prometheus collects the services' metrics and Grafana draws them.

1. Run the services with the metrics endpoint on (it is off by default because it exposes internals):
   `MANAGEMENT_ENDPOINTS=health,prometheus ./mvnw spring-boot:run` in each service.
2. Start the monitoring: `cd observability && docker compose up -d`
3. Open Grafana at http://localhost:3000 (the dashboard "URL Shortener: overview" is the home page).
4. Make the graphs move: `scripts/traffic.sh 60`

Prometheus is at http://localhost:9090 (Status, Targets shows whether each service is being read).
Stop everything with `docker compose down`, and add `-v` to wipe the history.

The dashboard is a JSON file under `observability/grafana/dashboards`, so changes are reviewed in Git like code.
Grafana reloads it within 10 seconds of a change to the file.
