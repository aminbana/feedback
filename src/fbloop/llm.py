"""Chat client for vLLM's OpenAI-compatible server (one request per call, no retries).

Reasoning comes from vLLM's reasoning parser (`reasoning_content` / `reasoning` fields); if the
server runs without one, a <think>...</think> prefix is split off the content instead.
"""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field

import httpx

SAMPLING_KEYS = ("temperature", "top_p", "top_k", "min_p", "presence_penalty", "frequency_penalty",
                 "repetition_penalty", "max_tokens", "seed", "stop")


class LLMError(RuntimeError):
    """HTTP error from the server (e.g. prompt longer than the context window) or a broken connection."""


class LLMTimeout(LLMError):
    pass


@dataclass
class Generation:
    model: str
    messages: list[dict]
    content: str
    reasoning: str
    finish_reason: str | None
    usage: dict = field(default_factory=dict)
    latency_s: float = 0.0
    request: dict = field(default_factory=dict)    # request body minus messages

    def to_json(self) -> dict:
        return asdict(self)

    def to_text(self) -> str:
        parts = [f"model: {self.model}   finish_reason: {self.finish_reason}   latency: {self.latency_s:.1f}s   "
                 f"usage: {self.usage}", ""]
        for m in self.messages:
            parts += [f"{'=' * 30} INPUT: {m['role']} {'=' * 30}", m["content"], ""]
        parts += [f"{'=' * 30} REASONING {'=' * 30}", self.reasoning, "",
                  f"{'=' * 30} OUTPUT {'=' * 30}", self.content, ""]
        return "\n".join(parts)


class LLMClient:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.name = cfg.get("model_path_resolved") or cfg.get("served_model_name") or cfg["hf_model"]
        self.url = f"http://{cfg.get('host', 'localhost')}:{int(cfg['port'])}/v1/chat/completions"
        self.served = cfg.get("served_model_name") or cfg["hf_model"]

    def request_body(self, messages: list[dict]) -> dict:
        body = {"model": self.served, "messages": messages}
        for k, v in (self.cfg.get("sampling") or {}).items():
            if k not in SAMPLING_KEYS:
                raise ValueError(f"unknown sampling key {k!r} (allowed: {SAMPLING_KEYS})")
            if k == "max_tokens" and (v is None or v == "auto"):
                continue     # vLLM then allows max_model_len - prompt tokens
            body[k] = v
        if self.cfg.get("chat_template_kwargs"):
            body["chat_template_kwargs"] = dict(self.cfg["chat_template_kwargs"])
        return body

    def chat(self, messages: list[dict], timeout: float | None) -> Generation:
        """`timeout` in seconds for the whole request; None = wait indefinitely (connecting still times out)."""
        if timeout is not None and timeout <= 0:
            raise LLMTimeout("no time left for the call")
        body = self.request_body(messages)
        t0 = time.time()
        connect = 30.0 if timeout is None else min(30.0, timeout)
        try:
            with httpx.Client(timeout=httpx.Timeout(timeout, connect=connect)) as client:
                r = client.post(self.url, json=body)
        except httpx.TimeoutException as e:
            limit = f"{connect:.0f}s (connect)" if isinstance(e, httpx.ConnectTimeout) else f"{timeout:.0f}s"
            raise LLMTimeout(f"{self.url}: no response within {limit} ({type(e).__name__})") from e
        except httpx.TransportError as e:
            raise LLMError(f"{self.url}: connection error: {e!r}") from e
        latency = time.time() - t0
        if r.status_code != 200:
            raise LLMError(f"{self.url}: HTTP {r.status_code}: {r.text[:4000]}")
        data = r.json()
        choice = data["choices"][0]
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
        if not reasoning and "</think>" in content:
            reasoning, content = content.split("</think>", 1)
            reasoning = reasoning.replace("<think>", "", 1)
        body.pop("messages")
        return Generation(model=data.get("model", self.served), messages=messages, content=content.strip(),
                          reasoning=reasoning.strip(), finish_reason=choice.get("finish_reason"),
                          usage=data.get("usage") or {}, latency_s=latency, request=body)
