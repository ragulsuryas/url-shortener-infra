# Failure behaviour

> Back to the [README](../README.md)

The most important table in this document. It states what each failure costs the user.

<p align="center"><img src="diagrams/failure-tree.png" alt="Failure behaviour" width="900"></p>

<sub>Diagram source: <a href="diagrams/failure-tree.mmd">failure-tree.mmd</a></sub>

| Failure | What the user sees | What protects the system |
|---|---|---|
| Redis down | Redirects still work, a little slower | Circuit breaker (Resilience4j), 500 ms Redis timeout, database fallback |
| Redis slow | Same, after the breaker trips | Timeouts, breaker counts slow calls |
| Kafka down | Redirects work. Some clicks are missing from stats | 200 ms max block, async send, never throws |
| analytics-service down | Stats panel says "unavailable". Everything else works | 2 s client timeout, 503 problem response |
| Analytics database down | Stats go stale, then catch up | Exponential back off, no offset commit on failure |
| Duplicate Kafka delivery | Nothing visible | `event_id` primary key, `ON CONFLICT DO NOTHING` |
| Redis down during rate limiting | Requests are allowed | **Fail open**, see [trade-offs](trade-offs.md#rate-limiting-fails-open) |
| PostgreSQL down | Cached links work for up to 5 minutes, then errors | Cache TTL. This is the one failure that is not hidden |

Every row above has an automated test: for example a real Kafka container, a broker that does not exist, a database that is stopped mid test, a Redis that is killed.
