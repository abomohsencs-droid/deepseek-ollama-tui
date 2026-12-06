# DeepSeek TUI for local Ollama on macOS

Use your downloaded DeepSeek 14B model in Terminal. The conversation, model status and multiline editor share one screen. The client sends chat requests to Ollama on your Mac. It uses no API key.

## Install and start

You need Ollama running with the model already downloaded, Python 3.10 or newer with pip and venv, and internet access for the initial installation. The client uses Ollama's explicit local-model routing. Ollama 0.23.2 supports it. If an older server rejects a model that appears in the list, update Ollama and try again.

Clone this repository, or extract the release ZIP. Open Terminal in that folder and run:

    ./install.sh && ./run.sh

When several models are installed, choose the number beside your 14B model. If the exact tag `deepseek-r1:14b` is installed, pressing Return accepts it as the default. If there is only one local model, the client selects it automatically. To see the installed names or start a particular one:

    ./run.sh --list
    ./run.sh --model deepseek-r1:14b

Use the exact name from your list. On later visits, start with `./run.sh` from the same folder.

## How the connection works

The client connects directly to loopback on port 11434 and requests local inference. If your Ollama server runs on another port on this Mac, use `./run.sh --port 11435` with the appropriate number. The installer downloads two hash-verified UI libraries from PyPI into a private environment in this folder. It leaves Ollama, its models and your shell settings alone.

Chat history stays in the client's memory. Each request includes the current message and earlier successful turns. Ollama returns the complete answer when generation finishes. A first reply may take longer while Ollama loads the weights. Your server's logging settings apply.

## Keyboard

| Key | Action |
| --- | --- |
| Enter | Send |
| Esc, then Enter | Insert a newline |
| Tab | Toggle request activity |
| Page Up / Page Down (Fn-↑ / Fn-↓ on a Mac laptop) | Page through chat |
| `/clear` | Clear the screen and start a new conversation after the reply finishes |
| Ctrl-C or `/quit` | Quit |

## Troubleshooting

- If the server is unreachable, open Ollama. If you use the command-line installation, run `ollama serve` in another Terminal window.
- If your 14B model does not appear, check `ollama list` on this Mac and verify the server port. This client never pulls model weights.
- `./run.sh --check` checks the Python UI offline. `./run.sh --list` checks the connection to Ollama.
- If Python is missing, install Python 3.10 or newer from python.org. For a certificate error during installation using python.org Python, run its bundled **Install Certificates.command**.
- Keep the installed folder in place. To relocate it, install from a fresh copy at the new location. To uninstall, quit and discard the client folder.

See DESIGN.md to adapt the interface.
