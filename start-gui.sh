#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

mkdir -p runtime

if [[ "${NOODLE_BACKEND:-unified}" == "classic" ]]; then
    export NOODLE_BACKEND=classic
    exec flock -n runtime/desktop.lock \
        /usr/bin/python3 -m interface.desktop
fi

exec flock -n runtime/desktop.lock \
    /usr/bin/python3 -m noodle_core.supervisor
