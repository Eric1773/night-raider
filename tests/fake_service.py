"""A made-up message service that does what ntfy.sh does, for the tests of the phone."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class Service(ThreadingHTTPServer):
    """Keeps all messages, and gives them to those who listen, one line for each."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Answer)
        self.messages, self.asked, self.refuse, self.ahead, self.cut = [], [], 0, 0, False
        self.news = threading.Condition()
        self.address = f"http://127.0.0.1:{self.server_port}"
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def add(self, topic, message, title=None, ago=0, **more):
        with self.news:
            made = {"id": f"m{len(self.messages)}", "time": int(time.time() + self.ahead - ago), "event": "message", "topic": topic,
                    "message": message, **more}
            self.messages.append(made | ({"title": title} if title else {}))
            self.news.notify_all()
        return made

    def drop(self):
        """All connections are lost."""
        with self.news:
            self.cut = True
            self.news.notify_all()

    def answers(self, many=1, seconds=5):
        """What the app has written, as soon as there is so much of it."""
        end = time.time() + seconds
        while len(found := [m for m in self.messages if m.get("title")]) < many and time.time() < end:
            time.sleep(0.02)
        return found


class Answer(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.server.refuse:
            return self.send_error(self.server.refuse)
        if self.path == "/":
            sent = json.loads(body)
            made = self.server.add(sent.pop("topic"), sent.pop("message"), sent.pop("title", None), **sent)
        else:
            made = self.server.add(self.path[1:], body.decode())
        answer = json.dumps(made).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def do_GET(self):
        s, parts = self.server, urlsplit(self.path)
        s.asked.append(since := parse_qs(parts.query)["since"][0])
        if s.refuse:
            return self.send_error(s.refuse)
        self.send_response(200)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self.piece({"event": "open", "time": int(time.time() + s.ahead), "topic": parts.path[1:-5], "id": "o"})
        known = [m["id"] for m in s.messages]
        at = known.index(since) + 1 if since in known else next((n for n, m in enumerate(s.messages) if m["time"] >= int(since)), len(known)) \
            if since.isdecimal() else 0
        with s.news:
            s.cut = False
            while True:
                while at < len(s.messages):
                    self.piece(s.messages[at])
                    at += 1
                self.piece({"event": "keepalive", "time": int(time.time() + s.ahead), "topic": parts.path[1:-5], "id": "k"})
                s.news.wait(20)
                if s.cut:
                    self.close_connection = True
                    return

    def piece(self, event):
        line = json.dumps(event).encode() + b"\n"
        self.wfile.write(b"%x\r\n%s\r\n" % (len(line), line))
        self.wfile.flush()
