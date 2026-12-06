#!/bin/sh
set -eu
tool_dir=$(CDPATH='' cd -P "$(dirname "$0")" && pwd)
if [ ! -x "$tool_dir/.tui-runtime/bin/python" ]; then
    echo 'Run ./install.sh in the app folder first.' >&2
    exit 1
fi
exec "$tool_dir/.tui-runtime/bin/python" -IB "$tool_dir/builder.py" "$@"
