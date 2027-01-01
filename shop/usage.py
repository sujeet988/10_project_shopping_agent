"""Counts input and output tokens for every model call in one request."""

import time

from langchain_core.callbacks import BaseCallbackHandler


class UsageTracker(BaseCallbackHandler):
    def __init__(self):
        self.records: list[dict] = []
        self._started: dict = {}

    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, **kwargs):
        # A model call made from inside a tool is the image analysis.
        node = (metadata or {}).get("langgraph_node")
        step = "vision" if node == "tools" else "reasoning"
        self._started[run_id] = (step, (metadata or {}).get("ls_model_name", "unknown"), time.perf_counter())

    def on_llm_end(self, response, *, run_id, **kwargs):
        step, model, started = self._started.pop(run_id, ("unknown", "unknown", time.perf_counter()))
        message = getattr(response.generations[0][0], "message", None)
        usage = getattr(message, "usage_metadata", None) or {}
        self.records.append({
            "step": step,
            "model": model,
            "input_tokens": usage.get("input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
            "latency_ms": round((time.perf_counter() - started) * 1000),
        })

    def totals(self) -> dict:
        return {
            "llm_calls": len(self.records),
            "input_tokens": sum(r["input_tokens"] for r in self.records),
            "output_tokens": sum(r["output_tokens"] for r in self.records),
        }
