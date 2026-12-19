# Architecture

> Back to the [README](../README.md)

## System

**Where everything runs**

<p align="center"><img src="diagrams/cloud-architecture.png" alt="Deployment architecture" width="100%"></p>

**How the parts talk to each other**

<p align="center"><img src="diagrams/system.png" alt="System architecture" width="100%"></p>

<sub>Diagram source: <a href="diagrams/system.mmd">system.mmd</a></sub>

### Inside each service

The three diagrams below open each box: the classes in call order, what each one protects against, and where the answer comes from.

**redirect-service** (the hot path)

<p align="center"><img src="diagrams/redirect-internals.png" alt="Inside redirect-service" width="100%"></p>

<sub>Diagram source: <a href="diagrams/redirect-internals.mmd">redirect-internals.mmd</a></sub>

**link-service**

<p align="center"><img src="diagrams/link-internals.png" alt="Inside link-service" width="100%"></p>

<sub>Diagram source: <a href="diagrams/link-internals.mmd">link-internals.mmd</a></sub>

**analytics-service**

<p align="center"><img src="diagrams/analytics-internals.png" alt="Inside analytics-service" width="100%"></p>

<sub>Diagram source: <a href="diagrams/analytics-internals.mmd">analytics-internals.mmd</a></sub>

**How to read it.** The red box is the **hot path**: it takes almost all of the traffic and must stay fast and available.
The dashed arrow is the only link from the hot path to Kafka, and it is deliberately **fire and forget**.

## The three services

The split follows three real differences: **how each part scales, how it fails, and who owns its data**.

| | link-service | redirect-service | analytics-service |
|---|---|---|---|
| **Job** | Accounts, create, list, delete links, serve stats to the UI | Turn a short code into a redirect | Count clicks, answer stats queries |
| **Traffic** | Low, steady | **Very high, bursty** (reads outnumber writes by orders of magnitude) | Medium, follows clicks |
| **Scales on** | Requests | Requests (many small instances) | Kafka consumer lag |
| **Owns** | `links`, `users` tables | Nothing (read-only on `links`, owns the cache) | `clicks` table (own database) |
| **If it is down** | No new links. **Existing links still redirect** | Product is down | **Redirects unaffected**, Kafka holds the events |
| **Port (local)** | 8081 | 8082 | 8083 |

Why not one service? See [Trade-offs](trade-offs.md#three-services-instead-of-one).

## Request flows

### Redirect (the hot path)

<p align="center"><img src="diagrams/redirect-flow.png" alt="Redirect sequence" width="900"></p>

<sub>Diagram source: <a href="diagrams/redirect-flow.mmd">redirect-flow.mmd</a></sub>

Key points:
- The click event is sent **after** the answer is decided and is **never awaited**. A slow or dead Kafka cannot slow a redirect.
- Only successful redirects count as clicks. 404 and 410 are not counted.
- The cache stores the link by numeric id with a 5 minute lifetime.

### Click event to dashboard

<p align="center"><img src="diagrams/click-flow.png" alt="Click event sequence" width="900"></p>

<sub>Diagram source: <a href="diagrams/click-flow.mmd">click-flow.mmd</a></sub>

Key points:
- Kafka is **at-least-once**. The database makes it effectively **exactly once** by ignoring duplicate event ids.
- All clicks for one code use the same key, so they land in the same partition and stay in order.
- If the database is down, the consumer retries with growing waits (1 s up to 30 s) and does not skip the message.
- If analytics is down, link-service answers **503 "Stats unavailable"** and the rest of the UI keeps working.

### Creating a link

<p align="center"><img src="diagrams/create-flow.png" alt="Create link sequence" width="900"></p>

<sub>Diagram source: <a href="diagrams/create-flow.mmd">create-flow.mmd</a></sub>

Limits: anonymous 10 per hour per IP, signed-in 100 per hour per user, sign-in and register 10 per 15 minutes per IP.
Anonymous links expire after at most 30 days.

## Short codes

A code must be short, **unique without coordination**, and **not guessable** (nobody should be able to walk through `1, 2, 3...` and read everyone's links).

<p align="center"><img src="diagrams/short-codes.png" alt="Short code encoding" width="900"></p>

<sub>Diagram source: <a href="diagrams/short-codes.mmd">short-codes.mmd</a></sub>

- The database assigns a plain increasing id. That guarantees **no collisions and no extra lookup table**.
- The id is passed through a **Feistel network**: 4 rounds over a 42 bit domain, round keys derived from a secret by SHA-256. Cycle walking keeps the result below 62^7.
- A Feistel network is a **bijection**: every id maps to exactly one code, and back. Redirect needs no code column and no index on it, only a primary key lookup.
- Both link-service and redirect-service hold the same secret and the same class. A test with fixed example codes keeps the two copies in step.

**What this is not.** It is not encryption. It stops enumeration and hides how many links exist. It does not protect secrets: anyone with the link can open it.

## Data model

<p align="center"><img src="diagrams/data-model.png" alt="Data model" width="900"></p>

<sub>Diagram source: <a href="diagrams/data-model.mmd">data-model.mmd</a></sub>

- `USERS` and `LINKS` live in link-service's database. `CLICKS` lives in **analytics-service's own database**: no service reads another service's click data directly.
- redirect-service reads `LINKS` through a **separate read-only database role**. See the trade-off(trade-offs.md#redirect-reads-the-links-table-directly).
