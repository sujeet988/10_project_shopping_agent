"""Streamlit front end. All agent work happens in the API (shop/api/main.py)."""

import os
import tempfile

import httpx
import streamlit as st

from shop.config import load_settings

settings = load_settings()
API_URL = (os.getenv("API_URL") or "http://localhost:8000").rstrip("/")

# The API accepts at most 50 messages of 4000 characters each.
MAX_HISTORY = 20
MAX_CHARS = 4000
IMAGE_LABEL = "Searching by image: "


def ask_api(messages: list[dict]) -> dict:
    """Send the conversation to the API and return its JSON reply."""
    payload = [
        # "api_content" is what the agent reads when it differs from what the user sees.
        {"role": m["role"], "content": m.get("api_content", m["content"])[:MAX_CHARS]}
        for m in messages[-MAX_HISTORY:]
    ]
    response = httpx.post(f"{API_URL}/chat", json={"messages": payload}, timeout=180)
    response.raise_for_status()
    return response.json()


def show(text: str) -> None:
    st.markdown(text.replace("$", r"\$"))


def usage_text(usage: dict) -> str:
    return (
        f"Tokens: {usage['input_tokens']} in, {usage['output_tokens']} out "
        f"({usage['llm_calls']} model calls)"
    )


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(page_title="AI Shopping Assistant", page_icon="🛒", layout="wide")

st.title("🛒 AI Shopping Assistant")
st.caption("Tell me what you want — I'll search, rate, and order the best match for you.")

if "messages" not in st.session_state:
    st.session_state.messages = []

# ---------------------------------------------------------------------------
# Sidebar — shop by image
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Shop by Image")
    st.caption("Upload a photo of a product and I'll find similar items in our store.")

    uploaded_file = st.file_uploader(
        "Upload product image", type=["jpg", "jpeg", "png", "webp"]
    )

    if uploaded_file:
        st.image(uploaded_file, width="stretch")

    if uploaded_file and st.button("Find similar products", width="stretch"):
        # The API reads the file from this folder, so both must run on the same machine.
        suffix = os.path.splitext(uploaded_file.name)[1] or ".jpg"
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=settings.upload_dir) as tmp:
            tmp.write(uploaded_file.getvalue())

        st.session_state.pending = {
            "role": "user",
            "content": IMAGE_LABEL + uploaded_file.name,
            "api_content": (
                "I uploaded a product image. Please analyze it and find similar products "
                f"in the store. Image path: {tmp.name}"
            ),
            "image_path": tmp.name,
        }

# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        show(msg["content"])
        if "usage" in msg:
            st.caption(usage_text(msg["usage"]))

if prompt := st.chat_input("e.g. I want organic honey under $15 with 4+ rating", max_chars=MAX_CHARS):
    st.session_state.pending = {"role": "user", "content": prompt}

if pending := st.session_state.pop("pending", None):
    with st.chat_message("user"):
        show(pending["content"])

    with st.chat_message("assistant"):
        result = None
        try:
            with st.spinner("Thinking…"):
                result = ask_api(st.session_state.messages + [pending])
        except httpx.ConnectError:
            st.error(f"Cannot reach the API at {API_URL}. Start it first, then send your message again.")
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 429:
                st.error(error.response.json()["detail"])
            else:
                st.error("The assistant could not answer. Check the API terminal and try again.")
        except httpx.HTTPError:
            st.error("The assistant could not answer. Check the API terminal and try again.")
        finally:
            if "image_path" in pending and os.path.exists(pending["image_path"]):
                os.remove(pending["image_path"])

    # A failed message is not kept, so the history stays valid.
    if result is not None:
        reply = result["reply"].replace("`", "").strip()
        reply = reply or "I did not get an answer. Please try again."
        st.session_state.messages.append(pending)
        st.session_state.messages.append(
            {"role": "assistant", "content": reply, "usage": result["usage"]}
        )
        st.rerun()
