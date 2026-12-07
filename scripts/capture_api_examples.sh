#!/usr/bin/env bash
# Sends every request in scripts/api_requests.txt to a running service and prints
# each request with its HTTP status and response.
#
#   bash scripts/capture_api_examples.sh http://127.0.0.1:8000
#   bash scripts/capture_api_examples.sh https://YOUR-SERVICE.onrender.com
#
# Needs curl and Python. On a free host that has been idle, the first request can
# take about a minute while the service starts; the script waits for it.
set -u
BASE="${1:?usage: capture_api_examples.sh BASE_URL}"
BASE="${BASE%/}"
PY="$(command -v python3 || command -v python)"
HERE="$(cd "$(dirname "$0")" && pwd)"

echo "# Output of scripts/api_requests.txt against $BASE"
echo "# The first line of each response is the HTTP status."

# Wait for the service (a cold start can take about a minute).
for _ in $(seq 1 30); do
  curl -sf -m 10 "$BASE/health" > /dev/null && break
  sleep 3
done

show() {
  echo "\$ curl -s \"$BASE$1\""
  curl -s -m 60 -w '\n%{http_code}' "$BASE$1" | "$PY" -c '
import json, sys
raw = sys.stdin.read()
body, code = raw.rsplit("\n", 1)
data = json.loads(body)
out = ["HTTP " + code, "{"]
items = list(data.items())
for i, (k, v) in enumerate(items):
    comma = "," if i < len(items) - 1 else ""
    if k == "data" and v:
        out.append("  \"data\": [")
        for j, row in enumerate(v):
            out.append("    " + json.dumps(row, ensure_ascii=False) + ("," if j < len(v) - 1 else ""))
        out.append("  ]" + comma)
    else:
        out.append("  " + json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) + comma)
out.append("}")
print("\n".join(out))
'
  echo
}

prev=""
while IFS= read -r line; do
  case "$line" in
    "# Requests used"*) ;;
    "#"*) [ -z "$prev" ] && echo; echo "$line"; prev=c ;;
    "") ;;
    *) [ "$prev" = "c" ] && echo; show "$line"; prev=r ;;
  esac
done < "$HERE/api_requests.txt"
