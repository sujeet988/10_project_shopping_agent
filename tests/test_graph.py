"""The ReAct loop with a scripted model: no API key and no network."""

import asyncio

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from shop.adapters.sqlite_usage import SqliteUsageStore
from shop.agent.graph import STOP_MESSAGE, build_graph
from shop.agent.tools import build_tools
from shop.usage import UsageTracker


class ScriptedModel(BaseChatModel):
    replies: list

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        reply = self.replies.pop(0)
        reply.usage_metadata = {"input_tokens": 10, "output_tokens": 2, "total_tokens": 12}
        return ChatResult(generations=[ChatGeneration(message=reply)])


def tool_call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"call-{name}"}])


def run(catalog, tmp_path, replies, max_steps=6, vision=None):
    tools = build_tools(catalog, vision, str(tmp_path))
    graph = build_graph(ScriptedModel(replies=replies), tools, "test", max_steps)
    tracker = UsageTracker()
    state = asyncio.run(graph.ainvoke({"messages": [("user", "hi")]}, config={"callbacks": [tracker]}))
    return state["messages"], tracker


def test_tool_result_goes_back_to_the_model(catalog, tmp_path):
    messages, tracker = run(catalog, tmp_path, [tool_call("get_ratings", product_ids=[1]), AIMessage("4.62 stars")])
    assert [m.type for m in messages] == ["human", "ai", "tool", "ai"]
    assert '"average_rating": 4.62' in messages[2].content
    assert tracker.totals() == {"llm_calls": 2, "input_tokens": 20, "output_tokens": 4}


def test_step_limit_stops_before_running_more_tools(catalog, tmp_path):
    messages, _ = run(catalog, tmp_path, [tool_call("checkout", product_id=1)], max_steps=1)
    assert messages[-1].content == STOP_MESSAGE
    assert not any(m.type == "tool" for m in messages)


def test_image_call_is_counted_as_vision(catalog, tmp_path):
    image = tmp_path / "photo.png"
    image.write_bytes(b"fake")
    replies = [tool_call("describe_product_image", image_path=str(image)), AIMessage("done")]
    _, tracker = run(catalog, tmp_path, replies, vision=ScriptedModel(replies=[AIMessage("honey")]))
    assert [r["step"] for r in tracker.records] == ["reasoning", "vision", "reasoning"]


def test_usage_is_saved_and_summed(db_path):
    store = SqliteUsageStore(db_path)
    record = {"step": "reasoning", "model": "m", "input_tokens": 10, "output_tokens": 2, "latency_ms": 5}
    store.save("request-1", [record, record])
    assert store.summary() == [{
        "step": "reasoning", "model": "m", "llm_calls": 2,
        "input_tokens": 20, "output_tokens": 4, "avg_latency_ms": 5.0,
    }]


def test_checkout_answers_without_another_model_call(catalog, tmp_path):
    messages, tracker = run(catalog, tmp_path, [tool_call("checkout", product_id=1)])
    assert messages[-1].content.startswith("Order #1 confirmed!")
    assert tracker.totals()["llm_calls"] == 1
