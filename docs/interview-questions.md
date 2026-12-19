# Interview questions, with short answers

Answers use facts from this project. Where something is not built or not measured, the answer says so: that honesty is part of a good answer.

## Design
**1. Walk me through the system.**
Three services. link-service owns links and users (create, list, delete, login). redirect-service answers `GET /{code}` with a 302: it checks Redis, falls back to Postgres, and publishes a click event to Kafka without blocking. analytics-service consumes click events and serves per-link stats. A UI sits on top. Production runs link, redirect and UI on Cloud Run with Neon Postgres and Upstash Redis.

**2. Why three services?**
They scale and fail differently. Redirects are the hot path (read-heavy, must stay up), link management is low traffic, analytics is a background consumer. Splitting means an analytics outage or a slow stats query cannot hurt redirects. Trade-off: more repos, deployments and contracts to maintain.

**3. How do you generate short codes?**
The database gives each link an id from a sequence. The code is Base62 of a scrambled id (a 4-round Feistel network, keyed by a secret), so codes look random but map back to the id and never collide. Sequential codes would let anyone enumerate every link.

**4. Why scramble instead of random strings?**
A random string needs a uniqueness check and a retry loop on collision. A bijection of a unique id is collision-free by construction and needs no extra database round-trip.

**5. 302 or 301?**
302. A 301 is cached by browsers, so clicks never reach us (no analytics) and a deleted or changed link keeps redirecting. The cost is more traffic to the redirect service.

**6. How would it handle 100x traffic?**
The redirect path is stateless, so add pods (HPA on CPU). The cache absorbs reads, so Postgres load is small. Next limits: Redis, then Postgres connections (pool size per pod times pods). I would measure the break point first, not guess. We have not found it yet.

**7. What are the single points of failure?**
Postgres (one database, no replica in this setup) and Redis (one instance). Redis loss is survivable. A Postgres outage hits uncached links. In production I would use a managed database with a replica.

## Caching and resilience
**8. What happens if Redis goes down?**
A circuit breaker (Resilience4j) plus a short Redis timeout (200 ms by default, set by `REDIS_TIMEOUT`) trips, and redirects read from Postgres instead. Latency rises, correctness does not. An automated test covers it, and a load test confirmed it: with Redis stopped mid-run at 1,000 requests per second there were zero failed requests and p99 stayed about 13 ms (hot keys, local cluster), while the breaker opened on both pods.

**9. What does a circuit breaker do?**
It stops calling a failing dependency after enough failures, so requests do not all wait for the timeout. After a pause it lets a few calls through (half-open) to see whether it has recovered.

**10. What about stale cache entries?**
Entries have a TTL (about 5 minutes). A deleted link can keep redirecting until its entry expires. This is an accepted limit, listed in trade-offs. The fix would be an invalidation event.

**11. Why fail open on rate limiting?**
If Redis is down, blocking all users would turn a cache failure into an outage. We allow requests instead, and accept that abuse is possible during the outage.

**12. How is abuse limited?**
Anonymous creation is limited per IP (10 per hour) and anonymous links expire within 30 days. Logged-in users have a higher limit. Passwords are hashed and tokens are JWTs.

## Kafka
**13. Why Kafka and not a simple queue?**
It is a durable, replayable log with partitions and consumer groups, which fits click events. The honest trade-off: at this scale a simpler queue would also work. Kafka was chosen to learn and show event-driven design.

**14. What delivery guarantee do you have?**
At-least-once. The producer sends asynchronously, and the consumer stores each event with `event_id` as the primary key and `ON CONFLICT DO NOTHING`, so a duplicate delivery is counted once. That makes processing effectively once.

**15. What if Kafka is down?**
The publisher waits at most 200 ms, never throws, and the redirect still succeeds. The click is dropped and counted in `clicks_publish_failed_total`. We chose losing a click over slowing a redirect.

**16. Why partition by code?**
Events for the same link stay in order within a partition, and different links spread over partitions so consumers can scale. The topic has 3 partitions, so at most 3 consumers work in parallel.

**17. What does the consumer do on failure?**
It retries with exponential backoff from 1 s to 30 s and does not commit the offset until the event is stored, so nothing is lost.

**18. Is Kafka in production?**
No. The producer and consumer are built and tested with a real Kafka container, but analytics and Kafka are not deployed. Redirects in production run with publishing off. Deploying it needs a broker and an always-on consumer instance, which has a monthly cost.

## Kubernetes
**19. What is Kubernetes and why use it?**
It runs containers across machines, restarts failed ones, spreads traffic and scales. We used it locally (k3d) to test packaging, health checks and monitoring. Production runs on Cloud Run, which is simpler for three small services.

**20. Pod, Deployment, Service, Ingress?**
A pod is one running copy. A Deployment keeps N pods running and replaces them gradually on change. A Service is a stable name that spreads requests across healthy pods. An Ingress routes outside traffic to a Service by hostname or path.

**21. Liveness and readiness probes?**
Liveness failing restarts the pod. Readiness failing removes the pod from traffic without restarting it. Our liveness check does not look at Redis or the database, so a Redis outage does not make the platform restart healthy pods.

**22. A pod is in CrashLoopBackOff. What do you do?**
`kubectl get pods`, then `kubectl describe pod` for events (image, probe, memory kill), then `kubectl logs` and `--previous` for the crash output.

**23. How do you deploy with zero downtime?**
Rolling updates plus a readiness probe, a `preStop` pause, graceful shutdown and a sufficient grace period. We saw a few failed requests right after a restart, so we have **not** verified this, and I say so.

**24. Requests versus limits?**
A request is what the scheduler reserves. A limit is the cap: exceeding the memory limit kills the pod, exceeding a CPU limit throttles it. Ours: 250m CPU and 384 Mi requested, memory limit 512 Mi, no CPU limit.

**25. Why a StatefulSet for Postgres?**
It gives a stable name and its own persistent volume that survives restarts. In production I would use a managed database and keep only stateless services in the cluster.

**26. ConfigMap versus Secret?**
Both inject settings. Secrets are for passwords and keys. They are base64-encoded, not encrypted by default, so access control and an external secrets manager matter. Ours are created with `kubectl create secret` and never committed.

**27. What does Helm give you?**
Templated manifests plus a values file, install, upgrade and rollback. One chart serves all our services, each with its own values file.

**28. k3s versus full Kubernetes?**
Same API and tools, packaged smaller (one binary, lighter datastore, Traefik bundled). On GKE you get full Kubernetes with a managed control plane.

**29. Why do production clusters have three control nodes?**
The control nodes vote on state, which needs a majority. Three tolerate one failure. Two would be worse than one, and four tolerate no more than three.

## Observability and load testing
**30. How do you monitor it?**
Micrometer metrics, scraped by Prometheus every 5 seconds, shown in a 26-panel Grafana dashboard stored as code: latency percentiles, cache hit ratio, breaker state, click drops, consumer lag, JVM and connection pools. Production uses Cloud Run's own metrics only.

**31. Why percentiles instead of averages?**
Averages hide the slow tail. p99 is what 1 in 100 users feels.

**32. How did you load test?**
k6 with a constant arrival rate, a warm-up phase, 1M seeded links and a skewed popularity distribution. Redirect p99 was about 11 ms at 1,000 requests per second, 0% errors, on a local k3d cluster on one laptop with k6 sharing that machine.

**33. Open versus closed load models?**
Closed: a fixed number of users who wait for each reply, so a slow server receives less load and hides its problems. Open: a fixed arrival rate, so a slow server builds a queue, like real traffic. We use open.

**34. Your first result was bad. What happened?**
p99 was 156 ms. k6 was recording each URL as a separate metric (hundreds of thousands of series), loading the test tool. After naming the requests, the same load gave about 11 ms. Lesson: check that the load generator is not the bottleneck.

**35. What is still unexplained?**
About 1 request in 1,000 takes 300 to 600 ms, and a few requests fail right after a rolling restart. GC, heap and CPU do not explain the tail. Next experiments: a lower rate and k6 on a separate machine.

**36. What did you not test?**
Redis down with cold keys, a pod killed under load, a rolling deploy under load, Kafka's effect on latency, anything above the break point I found (between 1,000 and 3,000 requests per second on a laptop), and any cloud environment.

## Production and security
**37. How is it deployed?**
GitHub Actions authenticates to Google Cloud with Workload Identity Federation (no stored keys), builds the image, pushes to Artifact Registry and deploys to Cloud Run. Secrets come from Secret Manager.

**38. Why Cloud Run and not Kubernetes?**
Three small services with spiky traffic: scale to zero, no cluster to run, low cost. Kubernetes helps when you need many services, custom networking or tight control. Trade-off: cold starts on the first request after idle.

**39. What would you improve next?**
Fix and verify zero-downtime deploys, find the cause of the tail latency, deploy analytics with managed Kafka, add tracing and logs, invalidate caches on link deletion, and run the benchmark in the cloud.

**40. What are the weaknesses of this project?**
Single Postgres and Redis, analytics not deployed, benchmark on one laptop, stale cache window after deletes, and unverified rolling deploys. Naming these yourself is better than being asked.
