"""FastAPI app. Run with: python -m uvicorn shop.api.main:app --reload"""

import logging
import uuid
from functools import lru_cache
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from shop.adapters.sqlite_usage import SqliteUsageStore
from shop.agent.graph import build_agent
from shop.config import load_settings
from shop.usage import UsageTracker

# Show the agent's steps in the terminal.
shop_logger = logging.getLogger("shop")
shop_logger.setLevel(logging.INFO)
if not shop_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    shop_logger.addHandler(handler)

logger = logging.getLogger(__name__)
app = FastAPI(title="Shopping Assistant API")


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[Message] = Field(min_length=1, max_length=50)


class Usage(BaseModel):
    llm_calls: int
    input_tokens: int
    output_tokens: int


class ChatResponse(BaseModel):
    reply: str
    request_id: str
    usage: Usage


@lru_cache
def get_agent():
    """Created on the first request, so importing this module needs no API key."""
    return build_agent(load_settings())


@lru_cache
def get_usage_store():
    return SqliteUsageStore(load_settings().db_path)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/usage")
def usage(store=Depends(get_usage_store)) -> list[dict]:
    """Total tokens per step and model."""
    return store.summary()


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, agent=Depends(get_agent), store=Depends(get_usage_store)) -> ChatResponse:
    request_id = str(uuid.uuid4())
    tracker = UsageTracker()
    logger.info("request %s started", request_id)
    try:
        result = await agent.ainvoke(
            {"messages": [m.model_dump() for m in request.messages]},
            # request_id also appears on the LangSmith trace, if tracing is on.
            config={"callbacks": [tracker], "metadata": {"request_id": request_id}},
        )
    except Exception as error:
        logger.exception("request %s failed", request_id)
        if getattr(error, "status_code", None) == 429:
            raise HTTPException(status_code=429, detail="The model's rate limit is reached. Please try again later.")
        raise HTTPException(status_code=502, detail="The assistant could not answer. Please try again.")
    finally:
        # Tokens are spent even when a later step fails.
        try:
            store.save(request_id, tracker.records)
        except Exception:
            logger.exception("could not save token usage")

    totals = tracker.totals()
    logger.info("request %s done: %s", request_id, totals)
    return ChatResponse(reply=result["messages"][-1].content, request_id=request_id, usage=totals)
