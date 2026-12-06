#!/bin/sh
set -eu
umask 077

install_builder() {
    if [ "$(uname -s)" != Darwin ]; then
        echo 'This installer is for macOS.' >&2
        return 1
    fi
    if ! python3 -I -c 'import ssl, sys, venv; sys.exit(sys.version_info < (3, 10))'; then
        echo 'Install Python 3.10 or newer with pip and venv, then reopen Terminal.' >&2
        return 1
    fi
    apps="$HOME/Applications"
    project="$HOME/Projects/deepseek-apps"
    dest="$apps/DeepSeek-Builder-1.2.0"
    mkdir -p "$apps"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
        echo 'The install location already exists. To start a previously installed copy, run:'
        echo '"$HOME/Applications/DeepSeek-Builder-1.2.0/build.sh" "$HOME/Projects/deepseek-apps"'
        return 1
    fi
    stage=$(mktemp -d "$apps/.deepseek-1.2.0.XXXXXXXX")
    bundle=DeepSeek-TUI-Ollama-Mac-1.2.0
    url="https://github.com/abomohsencs-droid/deepseek-ollama-tui/releases/download/v1.2.0/$bundle.zip"
    echo 'Downloading the macOS builder…'
    curl -fLsS --retry 2 --proto '=https' --proto-redir '=https' "$url" -o "$stage/release.zip"
    (cd "$stage" && echo '256e9c0520918cb981c4a8a0b154506f9059a391911971fcc183c4bb7ef7f2fb  release.zip' | /usr/bin/shasum -a 256 -c -)
    /usr/bin/ditto -x -k "$stage/release.zip" "$stage"
    "$stage/$bundle/install.sh"
    mkdir -p "$project"
    python3 -I -c 'import os, sys; os.symlink(sys.argv[1], sys.argv[2])' "$stage/$bundle" "$dest"
    echo 'Installed. On later visits run:'
    echo '"$HOME/Applications/DeepSeek-Builder-1.2.0/build.sh" "$HOME/Projects/deepseek-apps"'
    exec "$dest/build.sh" "$project"
}

install_builder
