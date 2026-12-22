#!/usr/bin/env bash
# The file-length part of the quality gate, run by CI and by `make file-length`.
set -euo pipefail

MAX_LINES=300

# A file over MAX_LINES today has its own cap, its line count today; it only goes
# down, and the line goes once the file is under MAX_LINES.
cap_for() {
  case "$1" in
    deribit_wrapper/authentication.py) echo 542 ;;
    deribit_wrapper/market_data.py) echo 495 ;;
    deribit_wrapper/account_management.py) echo 457 ;;
    deribit_wrapper/trading.py) echo 378 ;;
    tests/test_market_data.py) echo 430 ;;
    tests/test_trading.py) echo 355 ;;
    tests/test_signature_auth.py) echo 349 ;;
    tests/test_account_management.py) echo 332 ;;
    tests/test_authentication.py) echo 318 ;;
    *) echo "$MAX_LINES" ;;
  esac
}

status=0
while IFS= read -r f; do
  lines=$(($(wc -l <"$f")))
  cap=$(cap_for "$f")
  if [ "$lines" -gt "$cap" ]; then
    echo "$f has $lines lines, over its limit of $cap"
    status=1
  fi
done < <(git ls-files '*.py')
exit $status
