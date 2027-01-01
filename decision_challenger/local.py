"""Loopback-only adapter for llama.cpp. A complete fresh chat per call."""

from __future__ import annotations

import http.client
import json
import re
import time
from dataclasses import asdict, dataclass

from .core import Opinion

GRAMMAR = r"""root ::= "Finding: " [^\n\r]{1,126} "\nChoice: " [ABCD]"""
PATTERN = re.compile(r"Finding: ([^\r\n]{1,126})\nChoice: ([ABCD])")
MAX_TOKENS = 88


@dataclass(frozen=True)
class Generation:
    text: str
    finish: str
    prompt_tokens: int
    cached_tokens: int
    output_tokens: int
    elapsed_ms: int

    def parse(self) -> Opinion | None:
        matched = PATTERN.fullmatch(self.text)
        if self.finish != "stop" or matched is None:
            return None
        try:
            return Opinion(matched[2], matched[1].strip())
        except ValueError:
            return None

    def as_dict(self) -> dict:
        return asdict(self)


def payload(model: str, prompt: str, *, seed: int = 2029) -> dict:
    return dict(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        seed=seed,
        max_tokens=MAX_TOKENS,
        grammar=GRAMMAR,
        cache_prompt=True,
    )


class LocalModel:
    def __init__(self, model: str, port: int = 18581, timeout: float = 120.0):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("port must be between 1 and 65535")
        if not isinstance(model, str) or not re.fullmatch(r"[\w.-]{1,80}", model):
            raise ValueError("use a short local model alias")
        self.model = model
        self.port = port
        self.timeout = timeout

    def request(self, path: str, body: dict | None = None) -> dict:
        # No proxy discovery, URL redirection, external providers or credentials.
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
        try:
            conn.request(
                "GET" if body is None else "POST",
                path,
                None if body is None else json.dumps(body).encode(),
                {"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"local model returned HTTP {response.status}")
            return json.loads(response.read(1_000_000))
        finally:
            conn.close()

    def verify(self) -> None:
        aliases = [m["id"] for m in self.request("/v1/models")["data"]]
        if self.model not in aliases:
            raise RuntimeError("server alias differs from the requested model")

    def generate(self, text: str) -> Generation:
        t0 = time.monotonic()
        result = self.request("/v1/chat/completions", payload(self.model, text))
        elapsed = round((time.monotonic() - t0) * 1000)
        choice = result["choices"][0]
        usage = result["usage"]
        return Generation(
            choice["message"]["content"],
            choice["finish_reason"],
            usage["prompt_tokens"],
            usage.get("prompt_tokens_details", {}).get("cached_tokens", 0),
            usage["completion_tokens"],
            elapsed,
        )

    def __call__(self, text: str) -> Opinion:
        answer = self.generate(text).parse()
        if answer is None:
            raise ValueError("invalid model reply, no recommendation issued")
        return answer
