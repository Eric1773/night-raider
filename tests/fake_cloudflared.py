#!/usr/bin/env python3
"""What the program of Cloudflare does as far as the app can tell: a status page that knows the address."""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

port = int(sys.argv[sys.argv.index("--metrics") + 1].rpartition(":")[2])
began = time.time()


class Status(BaseHTTPRequestHandler):
    def do_GET(self):
        told = {"/quicktunnel": {"hostname": f"night-raid-{int(began * 1000)}.trycloudflare.com"}, "/ready": {"readyConnections": 1}}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(told.get(self.path, {})).encode())

    def log_message(self, *_):
        pass


HTTPServer(("127.0.0.1", port), Status).serve_forever()
