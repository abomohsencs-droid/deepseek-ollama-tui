# DeepSeek TUI for local Ollama on macOS

Use your downloaded DeepSeek 14B model in Terminal. The conversation, model status and multiline editor share one screen. The client sends chat requests to Ollama on your Mac. It uses no API key.

## Build apps and search the web

Open Ollama. With Python 3.10 or newer and the model already installed, paste this line into macOS Terminal. It downloads the versioned installer, verifies the release ZIP, installs a private Python runtime and opens the builder in your own project folder.

    p=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/abomohsencs-droid/deepseek-ollama-tui/v1.2.0/setup-mac.sh -o "$p" && /bin/sh "$p"

To start it again:

    "$HOME/Applications/DeepSeek-Builder-1.2.0/build.sh" "$HOME/Projects/deepseek-apps"

For a manual installation, extract the release ZIP into a new folder. In Terminal, switch to the extracted folder and run the following once. The installer downloads two pinned Python packages.

    ./install.sh

Choose a separate project folder and start the builder. Run these from the extracted TUI folder.

    mkdir -p "$HOME/Projects/deepseek-apps"
    ./build.sh "$HOME/Projects/deepseek-apps"

The default installed tag is `deepseek-r1:14b`. For a different name listed by `ollama list`, add `--model EXACT_TAG`. The app opens by showing the selected project. Try “Build a single-file HTML calculator in index.html and verify it.” During a task, the model can list and read project text files. It proposes edits as diffs and displays the exact shell commands before execution. Type `/yes` to approve one action or `/no` to stop the task. Page Up scrolls the preview. Approved edits to existing files save their preceding text in a private backup under the current user's Library/Application Support/DeepSeek Ollama TUI/Backups. The UI shows the backup filename.

| Enter in the builder | Result |
| --- | --- |
| `/search Python venv documentation` | Search the web and add titles and source links to the conversation |
| `/web https://docs.python.org/3/library/venv.html` | Read the page and its links |
| `/render https://developer.apple.com/documentation/swiftui` | Read a JavaScript page using Google Chrome in Applications and a temporary browser profile |
| `/list` or `/read index.html` | Inspect the selected project |
| `/run npm run build` | Run a noninteractive command in the project and return its exit status and output |
| `/help` or `/quit` | Show the controls or exit |

Web searches send the displayed query to DuckDuckGo, with Bing as a fallback. Page requests follow redirects. Rendered pages can also contact sites for their resources. A fresh Chrome profile has no personal browser logins. Sites can require sign-in or block automated access. Regular search and page reading work without Chrome. Queries, links, page text and command output are available to the local model for the conversation.

Shell commands run with your macOS account's file and network permissions. Read each command before approving it. Project files, dependencies and build scripts can execute code when you run them. The project folder is the shell's starting directory. Build commands time out after ten minutes. Use a separate Terminal for long-running development servers. Use your project's normal toolchain, such as Node and npm for a JavaScript app. The builder makes no automatic Git commits, pushes or deployments. Installing from the release ZIP gives you a tool folder without Git remotes. The 14B model can miss a step or produce faulty code. Check the command output and the app itself.

## Chat only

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
