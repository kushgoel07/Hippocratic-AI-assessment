"""
Single point of contact for the OpenAI API.

Design notes:
- Model is locked to gpt-3.5-turbo per the assignment constraints.
- Supports `n` sampling so judges can use self-consistency cheaply: input
  tokens are billed once per request when n>1, only output tokens scale.
- Supports parallel calls via a thread pool so the 9-persona judge panel
  runs concurrently without blocking on each persona sequentially.
- JSON-mode helper that retries on parse errors with a stricter nudge.
"""
from __future__ import annotations

import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Iterable

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

MODEL = "gpt-3.5-turbo"
_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Add it to the .env file in the "
                "project root and try again."
            )
        _client = OpenAI(api_key=key)
    return _client


def call_model(
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int = 1200,
    temperature: float = 0.7,
    n: int = 1,
    response_format_json: bool = False,
) -> list[str]:
    """
    Returns a list of completion strings (length == n).
    """
    messages: list[dict] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    kwargs: dict[str, Any] = dict(
        model=MODEL,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
        n=n,
    )
    if response_format_json:
        kwargs["response_format"] = {"type": "json_object"}

    resp = _get_client().chat.completions.create(**kwargs)
    return [choice.message.content or "" for choice in resp.choices]


def call_json(
    prompt: str,
    *,
    system: str | None = None,
    max_tokens: int = 1200,
    temperature: float = 0.2,
    n: int = 1,
    retries: int = 2,
) -> list[dict]:
    """
    Calls the model and parses each completion as JSON. Retries malformed
    responses with a stricter system suffix.
    """
    strict_system = (system or "") + (
        "\n\nReturn ONLY valid JSON. No markdown fences, no commentary."
    )
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        raw_list = call_model(
            prompt,
            system=strict_system,
            max_tokens=max_tokens,
            temperature=temperature,
            n=n,
            response_format_json=True,
        )
        parsed: list[dict] = []
        ok = True
        for raw in raw_list:
            try:
                parsed.append(json.loads(raw))
            except json.JSONDecodeError as e:
                last_err = e
                ok = False
                break
        if ok:
            return parsed
        time.sleep(0.4 * (attempt + 1))
    raise RuntimeError(f"Could not parse JSON after retries: {last_err}")


def parallel(
    funcs: Iterable[Callable[[], Any]],
    max_workers: int = 9,
    on_done: Callable[[int, int, int, Any], None] | None = None,
) -> list[Any]:
    """
    Run zero-arg callables concurrently. Preserves input order in the output.

    `on_done(index, completed_count, total, result)` fires from the calling
    thread (NOT a worker), so it is safe to drive UI frameworks like
    Streamlit that aren't thread-safe.
    """
    funcs_list = list(funcs)
    total = len(funcs_list)
    results: list[Any] = [None] * total
    completed = 0
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {pool.submit(fn): i for i, fn in enumerate(funcs_list)}
        for fut in as_completed(futs):
            i = futs[fut]
            results[i] = fut.result()
            completed += 1
            if on_done is not None:
                try:
                    on_done(i, completed, total, results[i])
                except Exception:
                    # Never let a UI callback break the pipeline
                    pass
    return results
