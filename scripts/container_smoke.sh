#!/usr/bin/env sh
# Build the container image, start it with no env vars (as QA tools do), and check the main pages answer.
# Usage: scripts/container_smoke.sh   (needs Docker; used by the `container` CI job)
set -eu
IMAGE=game-topup-demo:smoke
NAME=game-topup-smoke
PORT=${PORT:-18000}

docker build -q -t "$IMAGE" . >/dev/null
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" -p "127.0.0.1:$PORT:8000" --cap-drop ALL --security-opt no-new-privileges "$IMAGE" >/dev/null
trap 'docker logs --tail 40 "$NAME"; docker rm -f "$NAME" >/dev/null' EXIT

i=0
until curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -gt 60 ]; then echo "health check did not answer within 60 s"; exit 1; fi
  sleep 1
done
echo "GET /health: $(curl -fsS "http://127.0.0.1:$PORT/health")"

check() {  # path, expected HTTP status, text the body must contain
  out=$(curl -s -o /tmp/smoke-body -w '%{http_code}' "http://127.0.0.1:$PORT$1")
  if [ "$out" != "$2" ] || ! grep -q "$3" /tmp/smoke-body; then
    echo "FAILED $1: HTTP $out, expected $2 with \"$3\""; exit 1
  fi
  echo "ok $1 ($out)"
}
post() {  # path, JSON body, expected HTTP status, text the body must contain
  out=$(curl -s -o /tmp/smoke-body -w '%{http_code}' -H 'Content-Type: application/json' -d "$2" "http://127.0.0.1:$PORT$1")
  if [ "$out" != "$3" ] || ! grep -q "$4" /tmp/smoke-body; then
    echo "FAILED POST $1: HTTP $out, expected $3 with \"$4\": $(cat /tmp/smoke-body)"; exit 1
  fi
  echo "ok POST $1 ($out)"
}

check /accounts/login/ 200 "Username"
check /login 200 "Nomor HP"
check /sms 200 "Kotak SMS"
post /api/test/orders '{"items": ["300 Permata"], "promo": "HEMAT10", "phone": "089100000001"}' 201 '"order_id"'
post /api/test/synthetic/run '{}' 200 '"failed": 0'
