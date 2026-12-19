#!/usr/bin/env bash
# Inserts N links (ids 1..N) into the cluster's Postgres and writes their short codes for k6.
# Usage: ./seed.sh [count]       Needs the k3d cluster running and link-service started once (it creates the tables).
set -euo pipefail
N=${1:-1000000}
KEY="${CODE_SHUFFLE_KEY:-dev-shuffle-key}"   # same value as in charts/values/*.yaml
HERE="$(cd "$(dirname "$0")" && pwd)"
kubectl config current-context | grep -q k3d-urlshort || { echo "wrong kubectl context"; exit 1; }
kubectl exec -i -n urlshort postgres-0 -- psql -q -U postgres -d link_service <<SQL
TRUNCATE links;
INSERT INTO links (id, long_url) SELECT g, 'https://example.com/page/' || g FROM generate_series(1, $N) g;
SELECT setval('link_id_seq', $N);
ANALYZE links;
SQL
java -cp "$HOME/projects/link-service/target/classes" "$HERE/GenerateCodes.java" "$N" "$KEY" "$HERE/codes.txt"
echo "seeded $N links, codes in $HERE/codes.txt"
