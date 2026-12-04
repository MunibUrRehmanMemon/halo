"""Serve the replay locally and enable live comparisons when vLLM is configured."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlparse

from build_demo import DEMO_SELECTION
from conversation import Session, predict_turn
from judge_eval import dialogs
from pilot import MODEL

DIRECTORY = Path(__file__).parent / "demo"


class DemoHandler(SimpleHTTPRequestHandler):
    endpoint = os.getenv("VLLM_SERVER_URL")
    tuned = os.getenv("ORDER_EDIT_SERVED_NAME", "order-edit-ordinary")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIRECTORY), **kwargs)

    def reply(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if urlparse(self.path).path == "/api/config":
            self.reply(200, {"live": bool(self.endpoint)})
        else:
            super().do_GET()

    def do_POST(self):
        if self.path != "/api/compare" or not self.endpoint:
            self.reply(404, {"error": "Live comparison is unavailable."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError("Invalid request length")
            payload = json.loads(self.rfile.read(size))
            scenario_id = payload["scenario"]
            messages = payload["messages"]
            if type(scenario_id) is not int or not 0 <= scenario_id < len(DEMO_SELECTION):
                raise ValueError("Invalid scenario")
            if not isinstance(messages, list) or not 1 <= len(messages) <= 2:
                raise ValueError("Expected one or two messages")
            if any(not isinstance(message, str) or not 1 <= len(message.strip()) <= 240
                   for message in messages):
                raise ValueError("Invalid message")
        except (KeyError, TypeError, ValueError):
            self.reply(400, {"error": "Invalid comparison request."})
            return
        lookup = {name: (catalog, cart) for name, catalog, cart, _ in dialogs()}
        catalog, cart = lookup[DEMO_SELECTION[scenario_id][1]]

        def run(model):
            session = Session(catalog, dict(cart))
            predict = partial(predict_turn, self.endpoint, model, 42)
            for index, message in enumerate(messages):
                result = session.submit(str(index), message, predict)
            return result

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                base, tuned = pool.map(run, (MODEL, self.tuned))
        except (TimeoutError, URLError, KeyError, ValueError):
            self.reply(502, {"error": "Could not complete both model requests."})
            return
        self.reply(200, {"base": base, "tuned": tuned})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    arguments = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", arguments.port), DemoHandler) as server:
        print(f"Order Edit demo is at http://127.0.0.1:{arguments.port}", flush=True)
        server.serve_forever()
