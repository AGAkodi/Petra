"""The only way Petra calls an LLM: litellm + rate limiter + retries + on-disk cache.

Every call is cached under cache/llm/ keyed by (model, system, settings, messages), so reruns
and restarts cost nothing. Temperature is fixed at 0 and reasoning effort comes from LLM_REASONING
for every system, which keeps the comparison fair.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import random
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass

from petra import config

log = logging.getLogger("petra.llm")

CACHE = config.CACHE_DIR / "llm"
MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "300"))  # answer + reasoning, brief section 9
TEMPERATURE = 0.0
RETRIES = 6


@dataclass
class LLMResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    llm_ms: float
    model: str
    finish_reason: str = ""
    cached: bool = False


class RateLimiter:
    """Sliding 60-second window over requests and (estimated) tokens. Thread-safe."""

    def __init__(self, rpm: float | None, tpm: float | None):
        self.rpm, self.tpm = rpm, tpm
        self.reqs: deque[float] = deque()
        self.toks: deque[tuple[float, int]] = deque()
        self.lock = threading.Lock()

    def wait(self, est_tokens: int) -> None:
        while True:
            with self.lock:
                now = time.monotonic()
                while self.reqs and now - self.reqs[0] >= 60:
                    self.reqs.popleft()
                while self.toks and now - self.toks[0][0] >= 60:
                    self.toks.popleft()
                used = sum(t for _, t in self.toks)
                ok_r = self.rpm is None or len(self.reqs) < self.rpm
                ok_t = self.tpm is None or used + est_tokens <= self.tpm or not self.toks
                if ok_r and ok_t:
                    self.reqs.append(now)
                    self.toks.append((now, est_tokens))
                    return
                # sleep until the oldest entry that blocks us leaves the window
                oldest = self.reqs[0] if not ok_r else self.toks[0][0]
                pause = max(0.5, 60 - (now - oldest))
            time.sleep(min(pause, 30.0))


_limiter = RateLimiter(config.LLM_RPM, config.LLM_TPM)


def cache_key(model: str, system: str, messages: list[dict], max_tokens: int, reasoning: str) -> str:
    blob = json.dumps({"model": model, "system": system, "messages": messages, "max_tokens": max_tokens,
                       "temperature": TEMPERATURE, "reasoning": reasoning}, sort_keys=True)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def estimate_tokens(messages: list[dict], max_tokens: int) -> int:
    return sum(len(m["content"]) for m in messages) // 4 + max_tokens


def complete(messages: list[dict], system: str, model: str | None = None,
             max_tokens: int = MAX_TOKENS) -> LLMResult:
    """One chat completion. `system` names the calling system (baseline/graph_only/hybrid) for the cache key."""
    model = model or config.LLM_MODEL
    if not model:
        raise RuntimeError("LLM_MODEL is not set (see .env.example)")
    reasoning = config.LLM_REASONING
    key = cache_key(model, system, messages, max_tokens, reasoning)
    path = CACHE / key[:2] / f"{key}.json"
    if path.exists():
        r = LLMResult(**json.loads(path.read_text(encoding="utf-8")))
        r.cached = True
        return r

    import litellm  # imported lazily: slow import, not needed for cached runs

    litellm.suppress_debug_info = True
    kwargs = {"model": model, "messages": messages, "temperature": TEMPERATURE, "max_tokens": max_tokens}
    if reasoning and reasoning != "none":
        kwargs["reasoning_effort"] = reasoning
    if model.startswith("ollama/"):
        kwargs["api_base"] = os.getenv("OLLAMA_API_BASE")

    transient = (litellm.RateLimitError, litellm.ServiceUnavailableError, litellm.InternalServerError,
                 litellm.APIConnectionError, litellm.Timeout)
    for attempt in range(RETRIES):
        _limiter.wait(estimate_tokens(messages, max_tokens))
        t0 = time.perf_counter()
        try:
            resp = litellm.completion(**kwargs, timeout=120)
            break
        except transient as e:
            if attempt == RETRIES - 1:
                raise
            wait = min(90.0, 4 * 2 ** attempt) * (0.5 + random.random())
            log.warning("LLM %s (attempt %d), backing off %.0fs", type(e).__name__, attempt + 1, wait)
            time.sleep(wait)
    ms = (time.perf_counter() - t0) * 1000
    choice = resp.choices[0]
    usage = resp.usage or {}
    r = LLMResult(
        text=(choice.message.content or "").strip(),
        prompt_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
        completion_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
        llm_ms=round(ms, 1),
        model=model,
        finish_reason=str(choice.finish_reason or ""),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(r)), encoding="utf-8")
    tmp.replace(path)
    return r


async def acomplete(messages: list[dict], system: str, model: str | None = None,
                    max_tokens: int = MAX_TOKENS) -> LLMResult:
    return await asyncio.to_thread(complete, messages, system, model, max_tokens)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    msgs = [{"role": "user", "content": "Reply with exactly: pong"}]
    for i in range(2):
        r = complete(msgs, system="smoke")
        print(f"call {i + 1}: {r.text!r} prompt={r.prompt_tokens} completion={r.completion_tokens} "
              f"ms={r.llm_ms} cached={r.cached} finish={r.finish_reason}")
