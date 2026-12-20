#!/bin/sh
# Launch from Terminal on macOS or Linux. Use the full release directory.
set -eu
cd -P "$(dirname "$0")"
for candidate in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -I -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null; then
        exec "$candidate" -B -X utf8 start.py "$@"
    fi
done
printf '%s\n' "Python 3.11 or newer is required. See PLATFORMS.md for installation instructions." >&2
exit 2
