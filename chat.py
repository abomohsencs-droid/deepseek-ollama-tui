"""Full-screen local Ollama chat for macOS Terminal."""

import argparse
import asyncio
import http.client
import json
import sys
import threading
import time
import unicodedata

from prompt_toolkit import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import ConditionalContainer, HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl, UIContent, UIControl
from prompt_toolkit.utils import get_cwidth
from prompt_toolkit.filters import Condition
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea

DEFAULT_PORT = 11434
REQUEST_LIMIT = 256 * 1024
RESPONSE_LIMIT = 1024 * 1024


class ChatError(Exception):
    """An error message that is safe to display."""


def display_text(text):
    # Treat chat content as text even when it contains terminal control characters.
    return "".join(c for c in text if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Cs"})


def ollama_request(port, path, payload=None, timeout=10):
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    if body is not None and len(body) > REQUEST_LIMIT:
        raise ChatError("Conversation too long. Use /clear, then send a shorter message.")
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET" if body is None else "POST", path, body=body,
                     headers={"Content-Type": "application/json"} if body is not None else {})
        response = conn.getresponse()
        if response.status != 200:
            if response.status == 404 and path != "/api/tags":
                raise ChatError("Local model unavailable. Check 'ollama list' and update Ollama if needed.")
            if response.status >= 500:
                raise ChatError(f"Ollama returned HTTP {response.status}. Check the server and available memory.")
            raise ChatError(f"Ollama returned HTTP {response.status}. Check the installed model and Ollama version.")
        raw = response.read(RESPONSE_LIMIT + 1)
        if len(raw) > RESPONSE_LIMIT:
            raise ChatError("The Ollama response exceeded the size limit.")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("error"):
            raise ChatError("The local Ollama server returned an error.")
        return data
    except TimeoutError:
        raise ChatError("Ollama timed out. Check whether the model fits in memory.") from None
    except (OSError, http.client.HTTPException):
        raise ChatError(f"Cannot reach Ollama on this Mac at port {port}. Open Ollama or run 'ollama serve'.") from None
    except (ValueError, RecursionError):
        raise ChatError("The server returned invalid JSON. Check the Ollama port.") from None
    finally:
        conn.close()


def local_models(port):
    entries = ollama_request(port, "/api/tags").get("models")
    if not isinstance(entries, list):
        raise ChatError("The server did not return an Ollama model list.")
    names = set()
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("remote_host") or entry.get("remote_model"):
            continue
        name = entry.get("name")
        if not isinstance(name, str) or not name or not name.isascii() or not name.isprintable() or any(c.isspace() for c in name):
            continue
        if name.lower().endswith((":cloud", "-cloud", ":local")):
            continue
        names.add(name)
    return sorted(names)


def choose_model(names, requested):
    if not names:
        raise ChatError("No local models found. Check 'ollama list' on this Mac.")
    if requested is not None:
        if requested not in names:
            raise ChatError("That tag is unavailable locally. Use ./run.sh --list to see the exact names.")
        return requested
    if len(names) == 1:
        return names[0]
    default = "deepseek-r1:14b" if "deepseek-r1:14b" in names else None
    print("Choose a local Ollama model")
    for i, name in enumerate(names, 1):
        print(f"  {i}. {name}" + (" (default)" if name == default else ""))
    while True:
        choice = input("Model number: ").strip()
        if not choice and default:
            return default
        if choice.isascii() and choice.isdecimal() and len(choice) <= len(str(len(names))):
            i = int(choice)
            if 1 <= i <= len(names):
                return names[i - 1]
        print("Enter a number from the list.")


def check_model(port, name):
    # Ollama's explicit source suffix disallows server-side cloud routing.
    info = ollama_request(port, "/api/show", {"model": name + ":local"})
    if info.get("remote_host") or info.get("remote_model"):
        raise ChatError("Choose a downloaded model with local weights.")
    capabilities = info.get("capabilities")
    if capabilities is not None and "completion" not in capabilities:
        raise ChatError("This model does not support chat. Choose a local chat model.")


def request_reply(port, model, messages):
    data = ollama_request(port, "/api/chat", {"model": model + ":local",
                          "messages": messages, "stream": False}, timeout=900)
    message = data.get("message")
    if data.get("done") is not True or not isinstance(message, dict) or message.get("role") != "assistant":
        raise ChatError("Ollama returned an incomplete reply.")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ChatError("Ollama returned no answer text.")
    reply = display_text(content)
    if data.get("done_reason") == "length":
        reply += "\n[Reply reached the model's output limit.]"
    return reply


class Transcript(UIControl):
    """Read-only conversation, paged in physical terminal rows."""

    def __init__(self, text):
        self.set_text(text)
        self.height = 1
        self.rows = []

    def set_text(self, text):
        self.text = text
        self.width = None
        self.offset = 0  # Rows above the most recent page.

    def page(self, direction):
        maximum = max(0, len(self.rows) - self.height)
        stride = max(1, self.height - 1)
        self.offset = min(maximum, max(0, self.offset + direction * stride))

    def create_content(self, width, height):
        self.height = max(1, height)
        if self.width != width:
            self.width = width
            self.rows = []
            for logical_line in self.text.split("\n"):
                chars = []
                columns = 0
                for char in logical_line.expandtabs(4):
                    size = get_cwidth(char)
                    if size and columns and columns + size > max(1, width):
                        self.rows.append("".join(chars))
                        chars = []
                        columns = 0
                    chars.append(char)
                    columns += size
                self.rows.append("".join(chars))
        maximum = max(0, len(self.rows) - self.height)
        self.offset = min(maximum, self.offset)
        first = maximum - self.offset
        visible = self.rows[first:first + self.height]
        return UIContent(get_line=lambda i: [("", visible[i])],
                         line_count=len(visible), show_cursor=False)


class Chat:
    def __init__(self, port, model):
        self.port = port
        self.model = model
        self.messages = []
        self.events = []
        self.expanded = False
        self.busy = False
        self.started = 0.0
        self.state = "Ready"
        self.output = Transcript(f"Local Ollama chat · {model}\nType a message and press Enter.")
        self.input = TextArea(prompt="You › ", multiline=True, height=3, style="class:input")
        keys = KeyBindings()

        @keys.add("enter", eager=True)
        def send(event):
            self.submit(event.app)

        @keys.add("escape", "enter")
        def newline(event):
            self.input.buffer.insert_text("\n")

        @keys.add("tab")
        def details(event):
            self.expanded = not self.expanded

        @keys.add("pageup")
        def earlier(event):
            self.output.page(1)

        @keys.add("pagedown")
        def later(event):
            self.output.page(-1)

        @keys.add("c-c", eager=True)
        def quit_chat(event):
            event.app.exit()

        status = FormattedTextControl(self.status)
        details_panel = FormattedTextControl(lambda: "\n".join(self.events[-4:]) or "No requests yet.")
        self.app = Application(layout=Layout(HSplit([
            Window(self.output, style="class:chat"), Window(height=1, char="─", style="class:rule"),
            ConditionalContainer(Window(details_panel, height=4, style="class:activity"),
                                 filter=Condition(lambda: self.expanded)),
            Window(status, height=1, style="class:status", wrap_lines=False),
            self.input,
        ]), focused_element=self.input), full_screen=True, key_bindings=keys,
            refresh_interval=0.25, style=Style.from_dict({
                "chat": "bg:#0d1117 #e6edf3", "input": "bg:#1a1a2e #ffffff",
                "activity": "bg:#111820 #bdcad6", "status": "bg:#203044 #d9efff",
                "rule": "#526375",
            }))

    def status(self):
        activity = f"Waiting {int(time.monotonic() - self.started)}s" if self.busy else self.state
        return f" {activity}  ·  {self.model}  ·  Tab details  ·  /clear  ·  Ctrl-C quit"

    def show(self, line):
        text = self.output.text + "\n\n" + line
        self.output.set_text(text)

    def submit(self, app):
        prompt = self.input.text.strip()
        if not prompt:
            return
        if prompt == "/quit":
            app.exit()
            return
        if self.busy:
            return  # Keep the draft in the editor while a reply is in flight.
        self.input.buffer.reset(append_to_history=False)
        if prompt == "/clear":
            self.messages.clear()
            self.events.clear()
            self.output.set_text("New conversation.")
            self.state = "Ready"
            return
        self.show("You › " + display_text(prompt))
        pending = self.messages + [{"role": "user", "content": prompt}]
        self.started = time.monotonic()
        self.busy = True
        self.events.append("Request started")
        loop = asyncio.get_running_loop()

        def worker():
            try:
                reply = request_reply(self.port, self.model, pending)
                error = None
            except ChatError as exc:
                reply, error = None, str(exc)
            except Exception:
                reply, error = None, "Request failed."
            try:
                loop.call_soon_threadsafe(self.finish, pending, reply, error)
            except RuntimeError:
                pass  # The user closed the UI during the request.

        threading.Thread(target=worker, daemon=True).start()

    def finish(self, pending, reply, error):
        self.busy = False
        if error:
            self.show(error)
            self.state = "Request failed"
        else:
            self.messages = pending + [{"role": "assistant", "content": reply}]
            self.show("Assistant › " + reply)
            self.state = "Ready"
        elapsed = time.monotonic() - self.started
        self.events.append(f"{'Failed' if error else 'Completed'} in {elapsed:.1f}s")
        self.app.invalidate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify local UI imports offline")
    parser.add_argument("--list", action="store_true", help="list locally available model tags")
    parser.add_argument("--model", help="use the exact installed tag printed by --list")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="local Ollama port (default 11434)")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if args.check:
        print("OK — Python and terminal UI imports are available.")
        return
    if not args.list and (not sys.stdin.isatty() or not sys.stdout.isatty()):
        parser.exit(1, "Start ./run.sh in an interactive terminal.\n")
    try:
        names = local_models(args.port)
        if args.list:
            print("\n".join(names) if names else "No local models found.")
            return
        model = choose_model(names, args.model)
        check_model(args.port, model)
    except ChatError as exc:
        parser.exit(1, f"{exc}\n")
    except (EOFError, KeyboardInterrupt):
        parser.exit(1, "Model selection cancelled.\n")
    Chat(args.port, model).app.run()


if __name__ == "__main__":
    main()
