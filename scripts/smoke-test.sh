#!/usr/bin/env bash
# Sends one customer message to the running system and checks the answer.
set -euo pipefail
api="${1:-http://localhost:8080}/api"

for _ in $(seq 60); do curl -sf "$api/businesses/urban-cart" >/dev/null && break; sleep 1; done

id=$(curl -sf "$api/businesses/urban-cart/conversations" -H 'Content-Type: application/json' \
  -d '{"name":"Test","email":"test@example.com"}' | sed 's/.*"id":"\([^"]*\)".*/\1/')
curl -sf "$api/conversations/$id/messages" -H 'Content-Type: application/json' \
  -d '{"text":"How long does delivery take?"}' >/dev/null

for _ in $(seq 30); do
  if curl -sf "$api/conversations/$id" | grep -q "3 to 5 working days"; then echo "Works"; exit 0; fi
  sleep 1
done
echo "No answer in 30 seconds"
exit 1
