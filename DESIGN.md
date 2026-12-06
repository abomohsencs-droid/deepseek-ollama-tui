# Terminal interface

The vertical layout in `chat.py` puts the scrollable conversation above an expandable activity panel, one status line and a three-line editor. Page Up and Page Down move by the rendered height with one row of overlap. Tab toggles activity while focus stays in the editor.

At startup, `local_models` reads Ollama's installed model names from `GET /api/tags` and leaves out entries marked as remote. `choose_model` picks the only entry, prompts for a selection, or validates an explicit tag. `check_model` uses `POST /api/show` before opening chat. Both model inspection and inference append Ollama's explicit `:local` source suffix.

`Chat.submit` handles local commands and snapshots the successful conversation for one request. A background thread calls `request_reply`, which sends the selected model name and messages to `POST /api/chat` over a direct loopback connection. The response comes from `message.content` and is displayed as plain text. Only the main event loop updates the screen. Failed turns stay visible and are omitted from subsequent requests.

To change colors, layout or key bindings, edit `Chat.__init__`.

Project mode starts through `build.sh PROJECT` and reuses the same terminal layout and local model checks. The builder asks Ollama for one schema-constrained JSON action at a time. The terminal validates that action, obtains approval for writes, shell commands and external network requests, then returns the observed result to local inference. Direct commands work when a model needs guidance. Project file tools reject symbolic links and parent traversal. Shell commands run as the user. The client keeps the conversation in memory.
