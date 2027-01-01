"""The ReAct loop, written out in LangGraph.

    START -> model --(asks for a tool)--> tools --> model
                   --(plain answer)-----> END
                   --(too many steps)---> stop --> END

    After checkout the tool's own confirmation is the answer: tools -> confirm -> END
"""

import logging

from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode

from shop.adapters.groq_models import groq_model
from shop.adapters.sqlite_catalog import SqliteCatalog
from shop.agent.prompt import SYSTEM_PROMPT
from shop.agent.tools import build_tools
from shop.config import Settings

logger = logging.getLogger(__name__)

STOP_MESSAGE = "I could not finish that within the step limit. Please try a simpler request."


class State(MessagesState):
    steps: int  # number of model calls made for this request


def build_graph(llm, tools: list, system_prompt: str, max_steps: int):
    llm_with_tools = llm.bind_tools(tools)

    async def call_model(state: State) -> dict:
        """Reason: the model reads the conversation and either answers or asks for tools."""
        step = state.get("steps", 0) + 1
        reply = await llm_with_tools.ainvoke([SystemMessage(system_prompt), *state["messages"]])
        # Log tool names only. Arguments can contain personal data.
        action = ", ".join(call["name"] for call in reply.tool_calls) or "final answer"
        logger.info("step %s: %s", step, action)
        return {"messages": [reply], "steps": step}

    def next_node(state: State) -> str:
        if not state["messages"][-1].tool_calls:
            return END
        # No model call is left to read a tool result, so do not run the tool.
        return "stop" if state["steps"] >= max_steps else "tools"

    def stop(state: State) -> dict:
        logger.warning("step limit of %s reached", max_steps)
        return {"messages": [AIMessage(STOP_MESSAGE)]}

    def checkout_results(state: State) -> list[str]:
        """Results of any checkout calls in the latest round of tools."""
        results = []
        for message in reversed(state["messages"]):
            if not isinstance(message, ToolMessage):
                break
            if message.name == "checkout":
                results.append(message.content)
        return results[::-1]

    def after_tools(state: State) -> str:
        # Another model call could fail after the order is saved, and a retry would order twice.
        return "confirm" if checkout_results(state) else "model"

    def confirm(state: State) -> dict:
        return {"messages": [AIMessage("\n".join(checkout_results(state)))]}

    graph = StateGraph(State)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))  # Act, then observe the results
    graph.add_node("stop", stop)
    graph.add_node("confirm", confirm)
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", next_node, ["tools", "stop", END])
    graph.add_conditional_edges("tools", after_tools, ["model", "confirm"])
    graph.add_edge("confirm", END)
    graph.add_edge("stop", END)
    return graph.compile()


def build_agent(settings: Settings):
    tools = build_tools(
        SqliteCatalog(settings.db_path),
        groq_model(settings.vision_model),
        settings.upload_dir,
    )
    return build_graph(groq_model(settings.chat_model), tools, SYSTEM_PROMPT, settings.max_steps)
