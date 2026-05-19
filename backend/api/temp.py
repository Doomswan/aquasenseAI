html = """
<!DOCTYPE html>
<html>
    <head>
        <title>Chat</title>
    </head>
    <body>
        <h1>WebSocket Chat</h1>
        <form action="" onsubmit="sendMessage(event)">
            <input type="text" id="messageText" autocomplete="off"/>
            <button>Send</button>
        </form>
        <ul id='messages'>
        </ul>
        <script>
            var ws = new WebSocket("ws://localhost:8000/ws");
            ws.onmessage = function(event) {
                var messages = document.getElementById('messages')
                var message = document.createElement('li')
                var content = document.createTextNode(event.data)
                message.appendChild(content)
                messages.appendChild(message)
            };
            function sendMessage(event) {
                var input = document.getElementById("messageText")
                ws.send(input.value)
                input.value = ''
                event.preventDefault()
            }
        </script>
    </body>
</html>
"""

html2 = """
<!DOCTYPE html>
<html>
  <head>
    <title>AquaSense – WS Monitor</title>
    <style>
      body {
        font-family: sans-serif;
        margin: 40px;
        max-width: 900px;
        background: #fff;
        color: #111;
      }

      h1 {
        font-size: 1.15rem;
        margin: 0 0 6px;
      }

      #status {
        font-size: 0.85rem;
        margin-bottom: 20px;
        padding: 6px 10px;
        border-radius: 3px;
        display: inline-block;
      }

      #status.connecting  { background: #fff8e1; color: #856404; border: 1px solid #f0d070; }
      #status.connected   { background: #e8f5e9; color: #2e7d32; border: 1px solid #a5d6a7; }
      #status.disconnected{ background: #fdecea; color: #b71c1c; border: 1px solid #ef9a9a; }

      #log {
        height: 640px;
        overflow-y: auto;
        border: 1px solid #ccc;
        background: #f8f8f8;
        padding: 12px 16px;
        font-family: monospace;
        font-size: 0.78rem;
        line-height: 1.5;
      }

      #log p {
        margin: 0 0 14px;
        padding-bottom: 14px;
        white-space: pre-wrap;
        word-break: break-all;
        border-bottom: 1px solid #ddd;
      }

      #log p:last-child {
        border-bottom: none;
        margin-bottom: 0;
        padding-bottom: 0;
      }

      .ts {
        color: #888;
        font-size: 0.72rem;
        display: block;
        margin-bottom: 4px;
      }
    </style>
  </head>
  <body>
    <h1>AquaSense WS Monitor</h1>
    <div id="status" class="connecting">Connecting…</div>
    <div id="log"></div>

    <script>
      const WS_URL = "ws://localhost:8000/ws/readings";
      const RECONNECT_MS = 5000;

      const statusEl = document.getElementById("status");
      const logEl    = document.getElementById("log");

      let socket;

      function setStatus(text, cls) {
        statusEl.textContent = text;
        statusEl.className = cls;
      }

      function appendMessage(raw) {
        const p = document.createElement("p");

        const ts = document.createElement("span");
        ts.className = "ts";
        ts.textContent = new Date().toISOString();
        p.appendChild(ts);

        let body;
        try {
          body = document.createTextNode(JSON.stringify(JSON.parse(raw), null, 2));
        } catch {
          body = document.createTextNode(raw);
        }
        p.appendChild(body);

        logEl.appendChild(p);
        logEl.scrollTop = logEl.scrollHeight;
      }

      function connect() {
        setStatus("Connecting to " + WS_URL + "…", "connecting");
        socket = new WebSocket(WS_URL);

        socket.onopen = function () {
          setStatus("Connected — " + WS_URL, "connected");
        };

        socket.onmessage = function (event) {
          appendMessage(event.data);
        };

        socket.onclose = function () {
          setStatus("Disconnected. Reconnecting in 5 s…", "disconnected");
          setTimeout(connect, RECONNECT_MS);
        };

        socket.onerror = function () {
          setStatus("Connection error. Reconnecting in 5 s…", "disconnected");
          socket.close();
        };
      }

      connect();
    </script>
  </body>
</html>


"""