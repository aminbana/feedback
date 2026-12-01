import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fbloop.tasks.lcbpro.prepare import lcb_root

# 1983A "Array Divisibility" = lcbpro easy/0: printing 1..n is a valid answer (custom checker).
GOOD_1983A = """#include <bits/stdc++.h>
int main(){int t;scanf("%d",&t);while(t--){int n;scanf("%d",&n);for(int i=1;i<=n;i++)printf("%d ",i);puts("");}}"""
BAD_1983A = """#include <bits/stdc++.h>
int main(){int t;scanf("%d",&t);while(t--){int n;scanf("%d",&n);for(int i=1;i<=n;i++)printf("%d ",i==n?n+1:i);puts("");}}"""
TLE_1983A = """#include <bits/stdc++.h>
int main(){volatile unsigned long x=0; for(;;) x++;}"""
CE_1983A = """#include <bits/stdc++.h>
int main(){ this is not C++ }"""
BSS_1983A = """#include <cstdio>
int a[400000000]; int main(){printf("%d\\n",a[1]);}"""


def answer(code: str, text: str = "Here is my solution.") -> str:
    return f"{text}\n\n```cpp\n{code}\n```"


def have_problem(pid: str) -> bool:
    return (lcb_root() / "problems" / pid / ".complete").exists()


needs_1983A = pytest.mark.skipif(not have_problem("1983A"), reason="run tools/prepare_lcbpro.py --only 1983A")


class FakeVLLM:
    """Minimal /v1/chat/completions server. `script` is a list of answers (str) or callables
    (request body -> str) consumed in order; `delay` seconds are slept before each reply.
    GET /metrics reports `load` (requests of other clients) + the chat requests in progress as running."""

    def __init__(self):
        self.script, self.requests, self.delay = [], [], 0.0
        self.load, self.active, self.lock = 0, 0, threading.Lock()
        fake = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                if self.path == "/metrics":
                    data = (f'# HELP vllm:num_requests_running Number of requests running.\n'
                            f'vllm:num_requests_running{{engine="0",model_name="Qwen3.8-27B"}} {float(fake.load + fake.active)}\n'
                            f'vllm:num_requests_waiting{{engine="0",model_name="Qwen3.8-27B"}} 0.0\n').encode()
                    ctype = "text/plain"
                else:
                    data = json.dumps({"object": "list", "data": [{"id": "Qwen3.8-27B"}]}).encode()
                    ctype = "application/json"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                fake.requests.append(body)
                with fake.lock:
                    fake.active += 1
                try:
                    time.sleep(fake.delay)
                finally:
                    with fake.lock:
                        fake.active -= 1
                item = fake.script.pop(0) if fake.script else "no more scripted answers"
                content = item(body) if callable(item) else item
                out = {"model": body["model"], "choices": [{"message": {"role": "assistant", "content": content,
                       "reasoning_content": "thinking..."}, "finish_reason": "stop"}],
                       "usage": {"prompt_tokens": 10, "completion_tokens": 20}}
                data = json.dumps(out).encode()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


@pytest.fixture
def fake_llm():
    f = FakeVLLM()
    yield f
    f.close()
