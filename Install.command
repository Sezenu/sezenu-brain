#!/bin/sh
# Double-click in Finder for a fresh, skills-only personal workspace.
set -eu
cd -P "$(dirname "$0")"
sh ./sezenu.sh install
printf '\nPress Return to close. '
read -r reply || true
