#!/usr/bin/env bash
set -u

# Ensure our local bin (e.g. the pytest shim) is findable.
export PATH="/mnt/c/Users/madna/AppData/Local/Temp/opencode/bin:$HOME/bin:$PATH"

MAX_TRIES=6
attempt=1

while [ "$attempt" -le "$MAX_TRIES" ]; do
  echo "Attempt $attempt of 6"

  pytest tests/ -q
  exit_code=$?

  if [ "$exit_code" -eq 0 ]; then
    echo "✅ Tests passed on attempt $attempt"
    exit 0
  fi

  echo "❌ Tests failed, invoking opencode to fix implementation only"
  opencode run "Run pytest to see the current failures. Fix ONLY the implementation code in src/calculator.py so the tests pass. Do not edit any file under tests/. Make the smallest possible fix."

  attempt=$((attempt + 1))
done

echo "🛑 Reached 6 tries without passing tests. Stop condition or prompt needs work."
exit 1
