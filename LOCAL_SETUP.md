# Local setup and run

How to run the shopping assistant on Windows with PowerShell. Run every command from the project folder.

## 1. What you need

- Python 3.13
- A Groq API key from the [Groq Console](https://console.groq.com/keys)
- Internet access (the models run on Groq)
- Optional: a LangSmith API key, to see traces

No Azure account is needed.

## 2. First-time setup

```powershell
if (-not (Test-Path .\.venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .\.env)) { Copy-Item .\.env.sample .\.env }
if (-not (Test-Path .\store.db)) { .\.venv\Scripts\python.exe setup_db.py }
notepad .env
```

In `.env`, set your key and the chat model:

```dotenv
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
```

`openai/gpt-oss-20b` often failed with tool-calling errors in testing, so use the larger model.

## 3. Settings

| Name | Default | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | none | Required |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Chat model |
| `GROQ_VISION_MODEL` | `qwen/qwen3.8-27b` | Image model |
| `DB_PATH` | `store.db` | SQLite file for the API |
| `UPLOAD_DIR` | your temp folder | Only images in this folder can be analysed |
| `MAX_STEPS` | `6` | Most model calls the agent makes for one request |
| `LANGSMITH_TRACING` | `false` | Set to `true` to send traces |
| `LANGSMITH_API_KEY` | none | Needed only for tracing |
| `LANGSMITH_PROJECT` | LangSmith's default | Project name for traces |

`DB_PATH` and `MAX_STEPS` apply to the API. `UPLOAD_DIR` is used by the API and the app. `API_URL` is used by the app.

## 4. Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

All tests should pass. They use fake models and a temporary database, so they need no key and make no orders.

## 5. Run the API

```powershell
.\.venv\Scripts\python.exe -m uvicorn shop.api.main:app --reload
```

Open <http://localhost:8000/docs>. Press **Ctrl+C** to stop. The API has no sign-in, so keep it on your own machine.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Check that the API is running |
| `POST /chat` | Send a message |
| `GET /usage` | Token totals by step and model |

### Search

In `POST /chat`, choose **Try it out**, paste this and choose **Execute**:

```json
{"messages": [{"role": "user", "content": "organic honey under $20 with 4.5+ rating"}]}
```

### Order

The API does not remember earlier messages, so send the history with each request:

```json
{"messages": [
  {"role": "user", "content": "organic honey under $20 with 4.5+ rating"},
  {"role": "assistant", "content": "#1. Organic Raw Honey (ID:1) — $14.99 ★4.62 — organic"},
  {"role": "user", "content": "order number 1"}
]}
```

This saves a demo order in `store.db`.

## 6. Run the Streamlit app

Keep the API from section 5 running, and open a second terminal.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

Open <http://localhost:8501>. The app calls the API, shows the tokens used under each reply and deletes uploaded images after the request.

The API address defaults to `http://localhost:8000`. To change it, set `API_URL`. Photo search needs the app and API on the same machine, with the same `UPLOAD_DIR`.

## 7. See what the agent does

### In the API terminal

```text
INFO shop.agent.graph: step 1: search_products
INFO shop.agent.graph: step 2: get_ratings
INFO shop.agent.graph: step 3: final answer
```

### Token counts

Each `/chat` reply includes a `request_id` and the tokens used:

```json
"usage": {"llm_calls": 3, "input_tokens": 2947, "output_tokens": 450}
```

Counts are saved in the `token_usage` table. `GET /usage` shows the totals. Calls that fail return no token counts, so they are not included.

### LangSmith traces (optional)

Add these to `.env`, then restart the API:

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key_here
LANGSMITH_PROJECT=shopping-agent
```

Tracing sends your chat messages, tool results and any analysed images to LangSmith. Do not use it with personal data.

## 8. Common problems

| Problem | What to do |
| --- | --- |
| `/chat` returns 502 | Read the error in the API terminal. Check the key and the model in `.env`. |
| `Failed to parse tool call` or `Parsing failed` | Set `GROQ_MODEL=openai/gpt-oss-120b` |
| Reply says it could not finish within the step limit | Make the request simpler, or raise `MAX_STEPS` |
| `No module named shop` | Run the command from the project folder |
| Port 8000 is in use | Add `--port 8001` to the command |
| A change in `.env` has no effect | Stop the API and start it again |
| Rate limit error (429) | Groq limits requests per minute and per day. Wait, or set `GROQ_MODEL` to another model |

## 9. How the code is laid out

| Path | Contents |
| --- | --- |
| `shop/api/main.py` | FastAPI endpoints |
| `shop/agent/graph.py` | The ReAct loop |
| `shop/agent/tools.py` | Agent tools |
| `shop/services.py` | Interfaces for the database and usage store |
| `shop/adapters/` | Groq and SQLite code |
| `shop/usage.py` | Token counting |
| `shop/config.py` | Settings |
| `tests/` | Tests |
