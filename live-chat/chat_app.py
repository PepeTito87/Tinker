"""Live Chat — a simple real-time chat app.

Run it with:  python3 chat_app.py
Then open http://localhost:8000 in a browser.
Anyone on the same network can join at http://<your-ip>:8000

No external packages needed — it only uses the Python standard library.
Messages are pushed to browsers instantly using Server-Sent Events (SSE).
"""

import json
import queue
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8000
HISTORY_LIMIT = 100  # how many recent messages a newcomer sees

# ---------------------------------------------------------------------------
# Shared state
# ---------------------------------------------------------------------------

lock = threading.Lock()
history = []            # recent chat events
listeners = {}          # client_id -> queue of events to push


def broadcast(event):
    """Store an event and push it to every connected browser."""
    with lock:
        if event["type"] == "message":
            history.append(event)
            del history[:-HISTORY_LIMIT]
        targets = list(listeners.values())
    for q in targets:
        q.put(event)


def online_count():
    with lock:
        return len(listeners)


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------

class ChatHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # keep the terminal quiet
        pass

    # -- pages ------------------------------------------------------------

    def do_GET(self):
        if self.path == "/":
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/events":
            self.serve_events()
        else:
            self.send_error(404)

    def do_POST(self):
        if self.path != "/send":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        if length > 64_000:
            self.send_error(413)
            return
        try:
            data = json.loads(self.rfile.read(length))
            name = str(data.get("name", "")).strip()[:32] or "Anonymous"
            text = str(data.get("text", "")).strip()[:2000]
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_error(400)
            return
        if text:
            broadcast({
                "type": "message",
                "id": uuid.uuid4().hex,
                "name": name,
                "text": text,
                "time": time.strftime("%H:%M"),
            })
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # -- live event stream --------------------------------------------------

    def serve_events(self):
        client_id = uuid.uuid4().hex
        q = queue.Queue()

        with lock:
            listeners[client_id] = q
            backlog = list(history)

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()

        try:
            # replay recent history for the newcomer
            for event in backlog:
                self.push_event(event)
            broadcast({"type": "presence", "online": online_count()})

            while True:
                try:
                    event = q.get(timeout=15)
                except queue.Empty:
                    # heartbeat so dead connections get noticed
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self.push_event(event)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            with lock:
                listeners.pop(client_id, None)
            broadcast({"type": "presence", "online": online_count()})

    def push_event(self, event):
        payload = json.dumps(event, ensure_ascii=False)
        self.wfile.write(f"data: {payload}\n\n".encode("utf-8"))
        self.wfile.flush()


# ---------------------------------------------------------------------------
# The web page (HTML + CSS + JS in one string)
# ---------------------------------------------------------------------------

PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Live Chat</title>
<style>
  :root {
    --bg: #0f1220; --panel: #1a1f35; --panel2: #232a4a;
    --text: #e8eaf6; --muted: #8b93b8; --accent: #6c8cff; --me: #2e5cff;
  }
  * { box-sizing: border-box; margin: 0; }
  body {
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
    background: var(--bg); color: var(--text);
    height: 100vh; display: flex; flex-direction: column;
  }
  header {
    padding: 14px 20px; background: var(--panel);
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid #2b3357;
  }
  header h1 { font-size: 18px; font-weight: 600; }
  #online { font-size: 13px; color: var(--muted); }
  #online b { color: #4cd97b; }
  #messages {
    flex: 1; overflow-y: auto; padding: 20px;
    display: flex; flex-direction: column; gap: 10px;
  }
  .msg { max-width: 72%; padding: 9px 13px; border-radius: 14px;
         background: var(--panel2); align-self: flex-start;
         overflow-wrap: break-word; }
  .msg.mine { background: var(--me); align-self: flex-end; }
  .msg .meta { font-size: 11.5px; color: var(--muted); margin-bottom: 3px; }
  .msg.mine .meta { color: #c9d6ff; }
  .msg .meta .who { font-weight: 600; color: var(--accent); }
  .msg.mine .meta .who { color: #fff; }
  form {
    display: flex; gap: 10px; padding: 14px 20px;
    background: var(--panel); border-top: 1px solid #2b3357;
  }
  input {
    background: var(--bg); color: var(--text);
    border: 1px solid #333c68; border-radius: 10px;
    padding: 11px 14px; font-size: 15px; outline: none;
  }
  input:focus { border-color: var(--accent); }
  #text { flex: 1; }
  button {
    background: var(--accent); color: #fff; border: 0;
    border-radius: 10px; padding: 11px 22px;
    font-size: 15px; font-weight: 600; cursor: pointer;
  }
  button:hover { filter: brightness(1.1); }
  /* name dialog */
  #overlay {
    position: fixed; inset: 0; background: rgba(8,10,20,.75);
    display: flex; align-items: center; justify-content: center;
  }
  #overlay .card {
    background: var(--panel); padding: 30px; border-radius: 16px;
    display: flex; flex-direction: column; gap: 14px; width: min(90vw, 340px);
  }
  #overlay h2 { font-size: 17px; }
</style>
</head>
<body>
  <header>
    <h1>💬 Live Chat</h1>
    <span id="online"><b>●</b> <span id="count">1</span> online</span>
  </header>

  <div id="messages"></div>

  <form id="form">
    <input id="text" placeholder="Type a message…" autocomplete="off" maxlength="2000">
    <button>Send</button>
  </form>

  <div id="overlay">
    <div class="card">
      <h2>Pick a name to join</h2>
      <input id="nameInput" placeholder="Your name" maxlength="32" autofocus>
      <button id="joinBtn">Join chat</button>
    </div>
  </div>

<script>
  const messages = document.getElementById("messages");
  const form = document.getElementById("form");
  const text = document.getElementById("text");
  const overlay = document.getElementById("overlay");
  const nameInput = document.getElementById("nameInput");
  let myName = localStorage.getItem("chatName") || "";

  function join() {
    const n = nameInput.value.trim();
    if (!n) return;
    myName = n;
    localStorage.setItem("chatName", n);
    overlay.style.display = "none";
    text.focus();
  }
  document.getElementById("joinBtn").onclick = join;
  nameInput.onkeydown = e => { if (e.key === "Enter") join(); };
  if (myName) { nameInput.value = myName; join(); }

  function addMessage(m) {
    const div = document.createElement("div");
    div.className = "msg" + (m.name === myName ? " mine" : "");
    const meta = document.createElement("div");
    meta.className = "meta";
    const who = document.createElement("span");
    who.className = "who";
    who.textContent = m.name;
    meta.append(who, " · " + m.time);
    const body = document.createElement("div");
    body.textContent = m.text;
    div.append(meta, body);
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;
  }

  const seen = new Set();
  function connect() {
    const es = new EventSource("/events");
    es.onmessage = e => {
      const ev = JSON.parse(e.data);
      if (ev.type === "message") {
        if (seen.has(ev.id)) return;   // skip replayed history on reconnect
        seen.add(ev.id);
        addMessage(ev);
      } else if (ev.type === "presence") {
        document.getElementById("count").textContent = ev.online;
      }
    };
    es.onerror = () => { es.close(); setTimeout(connect, 2000); };
  }
  connect();

  form.onsubmit = async e => {
    e.preventDefault();
    const t = text.value.trim();
    if (!t || !myName) return;
    text.value = "";
    await fetch("/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: myName, text: t })
    });
  };
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Start
# ---------------------------------------------------------------------------

def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "localhost"


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), ChatHandler)
    print("Live Chat is running!")
    print(f"  On this computer:  http://localhost:{PORT}")
    print(f"  On your network:   http://{local_ip()}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
