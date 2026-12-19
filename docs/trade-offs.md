# Trade-offs

Each entry says what was chosen, what it costs, and what would change the decision.
They are the basis for the formal decision records planned next.

> Back to the [README](../README.md)

### Three services instead of one

| | |
|---|---|
| **Chosen** | link-service, redirect-service, analytics-service, separate repos and deployments |
| **Gains** | Redirects scale and fail independently of everything else. A bug in analytics cannot take down redirects. Clear data ownership |
| **Costs** | Three pipelines, three deployments, network calls between services, more to run and monitor, contracts to keep in step |
| **Honest note** | For this traffic, a single service (or two) would be the pragmatic production choice. Three were chosen deliberately to practise the boundaries and to make failure isolation real and testable |
| **Would change if** | There is one small team and no scaling difference between the parts: merge them |

### Kafka instead of a simpler queue

| | |
|---|---|
| **Chosen** | Kafka topic `clicks`, 3 partitions, key = code, consumer group `analytics` |
| **Gains** | Durable, replayable log. Many independent consumers can be added later. Ordering per code. Natural fit for high volume append only events |
| **Costs** | A broker to run. Always on cost, which does not scale to zero. More concepts (partitions, offsets, lag) |
| **Alternatives** | **RabbitMQ**: simpler routing, but no replay, and a second kind of broker for no gain here. **Google Pub/Sub**: managed and cheap at low volume, less control, ties the project to Google |
| **Would change if** | Click volume stays tiny and the bill matters more than the learning: Pub/Sub or an in database table |

### Drop clicks instead of blocking redirects

| | |
|---|---|
| **Chosen** | Publishing is async, waits at most 200 ms for metadata, never throws. A failure increments `clicks_publish_failed_total` |
| **Gains** | Redirect latency and availability do not depend on Kafka at all |
| **Costs** | **Click counts are approximate.** The first click after a cold start can be lost while the producer fetches metadata (seen in tests) |
| **Alternatives** | A bounded in memory queue with a background sender (fewer cold start drops, more code). An outbox table (no loss, but a database write on the hot path) |
| **Would change if** | Clicks become billable or legally exact: use an outbox |

### Redirect reads the links table directly

| | |
|---|---|
| **Chosen** | redirect-service reads link-service's `links` table through a read-only role |
| **Gains** | Simple. No sync pipeline. A cache miss is one primary key query |
| **Costs** | The two services are coupled to one table shape. A schema change must be coordinated |
| **Alternatives** | redirect owns its own copy, fed by events from link-service: clean boundary, but extra moving parts and eventual consistency to manage |
| **Would change if** | The schema starts changing often, or the database becomes the bottleneck |

### 302 instead of 301

| | |
|---|---|
| **Chosen** | `302 Found` |
| **Gains** | Browsers do not cache it, so every click reaches us: analytics works, and a deleted or expired link actually stops working |
| **Costs** | More redirect traffic than a 301 would cause |
| **Would change if** | Analytics and revocation do not matter and load is the problem |

### Scrambled codes instead of sequential

| | |
|---|---|
| **Chosen** | Feistel shuffle of the id, then Base62 ([short codes](architecture.md#short-codes)) |
| **Gains** | Codes cannot be enumerated. No collisions. No lookup table |
| **Costs** | A secret that must never change (changing it breaks every existing link). Codes always 7 characters. Not real encryption |
| **Alternatives** | Random codes with a uniqueness check: simple, but needs a retry loop and a unique index on the code. Plain Base62 of the id: simplest, but guessable |

### Rate limiting fails open

| | |
|---|---|
| **Chosen** | If Redis is unavailable, requests are allowed |
| **Gains** | A cache outage does not become a creation outage |
| **Costs** | For the duration of the outage, nothing limits abuse |
| **Would change if** | Abuse is the bigger risk than downtime: fail closed |

### Cloud Run now, GKE later

| | Cloud Run | GKE |
|---|---|---|
| **Cost when idle** | Scales to zero, close to nothing | Cluster fee and always on pods (and disks, load balancer) |
| **Cold start** | Yes, noticeable on a JVM | None |
| **Operations** | Almost none | Real work: manifests, autoscaling, upgrades |
| **Fits Kafka** | Poorly (needs a broker somewhere) | Well |
| **Fits a latency goal** | Weaker (cold starts, limited control) | Stronger, but you pay for it |

The plan is to run the same load tests on GKE, then destroy it with Terraform so the cost is only the hours used.

### Cache lifetime and stale links

| | |
|---|---|
| **Chosen** | Cache entries live 5 minutes |
| **Gains** | Simple. A cache miss is cheap and self healing |
| **Costs** | A deleted link can keep redirecting for up to 5 minutes |
| **Fix** | Publish a "link changed" event from link-service and have redirect-service evict that entry. Planned |
