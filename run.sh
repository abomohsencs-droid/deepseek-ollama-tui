#!/bin/sh
set -eu
cd -P "$(dirname "$0")"
if [ ! -x .tui-runtime/bin/python ]; then
    printf '%s\n' 'Run ./install.sh from this folder first.' >&2
    exit 1
fi
exec .tui-runtime/bin/python -IB chat.py "$@"
