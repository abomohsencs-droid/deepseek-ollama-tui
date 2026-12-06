#!/bin/sh
set -eu
umask 077
cd -P "$(dirname "$0")"
if [ -e .tui-runtime ] || [ -L .tui-runtime ]; then
    printf '%s\n' 'A runtime already exists here. Use ./run.sh --check, or install in a fresh copy of the folder.'
    exit 1
fi
py=''
for candidate in python3 python3.14 python3.13 python3.12 python3.11 python3.10; do
    if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -I -c 'import sys, ssl, venv; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        py="$candidate"
        break
    fi
done
if [ -z "$py" ]; then
    printf '%s\n' 'Install Python 3.10 or newer for macOS from python.org, reopen Terminal and run this installer again.' >&2
    exit 1
fi
runtime=$(mktemp -d ./.tui-python.XXXXXXXX)
printf 'Installing the terminal UI in %s\n' "$runtime"
"$py" -I -m venv "$runtime"
PIP_CONFIG_FILE=/dev/null "$runtime/bin/python" -I -m pip --isolated --disable-pip-version-check --no-input install \
    --index-url https://pypi.org/simple --no-cache-dir --no-deps --only-binary=:all: --require-hashes -r requirements.txt
"$runtime/bin/python" -IB chat.py --check
"$py" -I -c 'import os, sys; os.symlink(sys.argv[1], ".tui-runtime")' "$runtime"
printf '%s\n' 'Ready. Start a chat with ./run.sh'
