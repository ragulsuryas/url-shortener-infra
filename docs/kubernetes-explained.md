# Kubernetes explained, with our setup

## The machines
| Term | Meaning | In our cluster |
|---|---|---|
| **Cluster** | The whole group of machines run as one system | `urlshort` |
| **Node** | One machine | 3 Docker containers (k3s) |
| **Control node** (control plane) | The brain: stores state, schedules pods, answers `kubectl`. Does not normally run apps | `k3d-urlshort-server-0` |
| **Worker node** | Runs the app pods | `agent-0`, `agent-1` |

Production clusters use 3 control nodes, so the cluster tolerates one failing. The nodes vote, and a change needs a majority (2 of 3). 4 nodes tolerate no more failures than 3, so people use odd numbers.
Managed clusters such as GKE run the control plane for you.

## The tools
| Tool | Does | Notes |
|---|---|---|
| **k3s** | A lightweight, certified Kubernetes. Same API as full Kubernetes (k8s) | Runs on every node |
| **k3d** | Runs k3s nodes as Docker containers on a laptop | Only used locally, to create or delete the cluster |
| **kubectl** | Command-line remote control for any cluster | Works the same locally and on GKE |
| **helm** | Package manager: installs an app from a chart and a values file | One chart for all our services |

## What runs your app
| Object | Meaning |
|---|---|
| **Pod** | One running copy of your app (one or more containers) |
| **Deployment** | "Keep N copies of this image running, replace them gradually on change". Creates a ReplicaSet behind the scenes |
| **StatefulSet** | Like a Deployment, for apps with data: stable name and its own disk. We use it for Postgres |
| **Job / CronJob** | Run something once, or on a schedule |
| **DaemonSet** | One pod on every node (log or monitoring agents) |

## Reaching your app
| Object | Meaning |
|---|---|
| **Service** | A stable internal name and address that spreads requests over the healthy pods (e.g. `postgres:5432`). Balances between pods, which may sit on different nodes |
| **Ingress** | Routes outside traffic to a Service by hostname or path. Traefik reads our Ingress rules |
| **Load balancer** | The way in from outside. k3d creates a small one on `localhost:8080`. On GKE, Google creates a cloud load balancer. Not built into Kubernetes |

Request path locally: browser or k6, then `localhost:8080`, then Traefik, then a Service, then one pod.

## Settings and storage
| Object | Meaning |
|---|---|
| **ConfigMap** | Normal settings (our Postgres init script, Prometheus config) |
| **Secret** | Passwords and keys. Created with `kubectl create secret`, never committed |
| **Volume / PersistentVolumeClaim (PVC)** | Disk space that survives pod restarts. Postgres claims 2 GB, k3s provides it with the `local-path` class |
| **Namespace** | A named folder inside the cluster: `urlshort`, `monitoring`, `kube-system`. It is a logical grouping, not tied to a node. Pods from any namespace can share a node |

## Keeping it healthy
| Object | Meaning | Ours |
|---|---|---|
| **Startup probe** | Gives a slow-starting app time before other probes begin | `/actuator/health/liveness`, up to about 2 minutes |
| **Readiness probe** | Only send traffic when this passes | `/actuator/health/readiness` |
| **Liveness probe** | Restart the pod if this fails | `/actuator/health/liveness` |
| **Requests and limits** | Guaranteed and maximum CPU and memory | redirect: request 250m CPU and 384 Mi, memory limit 512 Mi |
| **HPA** | Adds or removes pods on load (not set up yet) | planned |
| **PodDisruptionBudget** | Keeps enough pods up during maintenance (not set up yet) | planned |

`250m` CPU means a quarter of one core.

## Data inside or outside the cluster?
Teams commonly run stateless services in Kubernetes and keep Postgres, Redis and Kafka outside as managed services, because running state safely is hard. Our local cluster runs Postgres and Redis inside it, only so the benchmark is self-contained. Kafka operators such as Strimzi exist for teams that run Kafka on Kubernetes.

## k3s or full Kubernetes?
The charts, `kubectl` commands and objects are the same. k3s is smaller: one binary, a lighter default datastore, and Traefik and metrics-server bundled. On GKE you get full Kubernetes with a managed control plane.

## How you control a cluster from outside
`kubectl` and `helm` are programs that run on your laptop (or in a CI job). They read a kubeconfig file holding the cluster address and a credential, and send requests to the API server on the control node. Files from the repo are never copied onto the machines.
