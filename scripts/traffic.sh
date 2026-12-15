#!/usr/bin/env bash
# Sends steady traffic to the local services so the Grafana graphs have something to show.
# Usage: scripts/traffic.sh [seconds] [parallel requests]      Defaults: 60 seconds, 4 at a time.
# Needs link-service (8081) and redirect-service (8082) running locally. Creates one throwaway test user and link.
set -euo pipefail

SECONDS_TO_RUN="${1:-60}"
PARALLEL="${2:-4}"
EMAIL="traffic-$RANDOM@example.com"
PASSWORD="local-$RANDOM-$RANDOM"

curl -s -o /dev/null -X POST localhost:8081/api/v1/auth/register -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"
TOKEN=$(curl -s -X POST localhost:8081/api/v1/auth/login -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["accessToken"])')
CODE=$(curl -s -X POST localhost:8081/api/v1/links -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"longUrl":"https://example.com/traffic"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)["code"])')
echo "Sending traffic for ${SECONDS_TO_RUN}s to short code $CODE ..."

END=$((SECONDS + SECONDS_TO_RUN))
while [ $SECONDS -lt $END ]; do
  # mostly real redirects with a referrer, some unknown codes (404), some without a referrer
  for _ in $(seq 1 "$PARALLEL"); do
    curl -s -o /dev/null -H "Referer: https://twitter.com" "localhost:8082/$CODE" &
    curl -s -o /dev/null "localhost:8082/$CODE" &
  done
  curl -s -o /dev/null "localhost:8082/Abc123Z" &
  wait
done
echo "Done."
