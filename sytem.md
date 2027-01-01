# AI Shopping Assistant architecture

The assistant runs as a single Streamlit application. A LangChain agent uses Groq to interpret requests and choose Python tools. SQLite stores the catalog, reviews and demo orders. Checkout creates a local record. The project has no payment or shipping integration.

## Components and data flow

```mermaid
flowchart TD
    User["Browser"] <-->|Chat and photos| UI["app.py · Streamlit"]
    UI <-->|Message history and reply| Agent["shopping_agent.py · LangChain agent"]
    Agent <-->|Messages and tool results| Chat["Groq · Qwen"]
    Agent --> Search["search_products"]
    Agent --> Rating["get_rating"]
    Agent --> Image["describe_product_image"]
    Agent --> Order["checkout"]
    Image <-->|Image and attributes| Vision["Groq · Llama Scout"]
    Search -->|Read products| DB[("store.db · SQLite")]
    Rating --> Reviews["reviews_api.py"]
    Reviews -->|Read reviews| DB
    Order -->|Read product and insert order| DB
    Setup["setup_db.py · manual setup"] -.->|Seed data| DB
```

| File | Responsibility |
| --- | --- |
| [app.py](app.py) | Renders chat and image upload, keeps messages in Streamlit session state and calls the agent. |
| [shopping_agent.py](shopping_agent.py) | Loads environment variables, creates both Groq clients, defines four tools and sets the agent instructions. |
| [reviews_api.py](reviews_api.py) | Calculates ratings through local Python functions. Runs in the same process as the app. |
| [setup_db.py](setup_db.py) | Creates tables and loads sample products and reviews when run manually. |
| [requirements.txt](requirements.txt) | Lists the Python packages installed with pip. |

## How a request works

### Text search

For a request such as “Find organic honey under $15 with at least 4 stars” the intended flow is:

1. Streamlit appends the request to `st.session_state.messages` and passes the conversation to `agent.invoke()`.
2. Groq's `qwen/qwen3-32b` model chooses tool calls. For this example, it can call `search_products(query="honey", max_price=15, is_organic=True)`.
3. SQLite matches the keyword in the name, description or category. It applies an inclusive price ceiling and the organic filter. A product with honey in its description can also match.
4. The agent calls `get_rating(product_id)` for each candidate. The model applies the requested minimum rating and presents a numbered list with product IDs.
5. Streamlit saves the final reply in session state and reruns the page. Chat history stays in the session. SQLite persists orders across sessions.

### Image search

Streamlit saves an uploaded photo to a temporary file and adds its path to the chat. The agent calls `describe_product_image`, which reads the file and sends a Base64-encoded image to Groq's `meta-llama/llama-4-scout-17b-16e-instruct` model. The model returns a product type, search term, organic status and description. The agent uses those attributes to search the same catalog.

### Checkout

When a shopper types “order number 2”, the agent looks up the second result's product ID in its previous reply. The list position and database ID can differ. The `checkout` tool reads the current product name and price, inserts one order, commits the transaction and returns the order ID. Any delivery estimate in the response is simulated.

## SQLite data model

| Table | Columns | Relationship |
| --- | --- | --- |
| `products` | `id`, `name`, `category`, `price`, `description`, `is_organic` | One row per product |
| `reviews` | `id`, `product_id`, `rating`, `reviewer_name`, `review_text` | Many reviews can reference one product |
| `orders` | `id`, `product_id`, `product_name`, `price`, `ordered_at` | Each order references one product and records its name and price at checkout |

**Preserve the existing store.** Git excludes `store.db` to keep local orders private. On a fresh clone, `setup_db.py` creates a store with 32 sample products. Running it again replaces seeded product rows and deletes all reviews before inserting the samples.

## Run locally with PowerShell

1. Open PowerShell in the project directory. For a fresh checkout, create the environment and install dependencies. Skip this step if the environment is already installed.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. Create a local configuration file if needed.

   ```powershell
   if (-not (Test-Path .env)) { Copy-Item .env.sample .env }
   notepad .env
   ```

   Replace the `GROQ_API_KEY` placeholder with your key and save the file. Both model clients initialize when the app imports `shopping_agent.py`. Keep the key private.

3. Create the sample database only if it is missing.

   ```powershell
   if (-not (Test-Path .\store.db)) { .\.venv\Scripts\python.exe setup_db.py }
   ```

4. Start Streamlit and open [localhost:8501](http://localhost:8501).

   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
   ```

5. Try the honey query above or upload [resources/oats.png](resources/oats.png). Press **Ctrl+C** in PowerShell to stop the server.

To check the reviews database independently of Groq, run `.\.venv\Scripts\python.exe reviews_api.py`.

## Architecture review

| Priority | Current behavior | Recommended change before wider use |
| --- | --- | --- |
| High | The image tool opens a model-supplied file path and sends the contents to Groq. Uploaded temporary files remain on disk. | Restrict reads to the current session's validated upload and remove temporary files after use. |
| High | The agent prompt asks for confirmation, but the checkout tool accepts a product ID alone. Repeated calls create additional orders. | Require confirmation of the item and price in the UI, then reject duplicate submissions. |
| Medium | Each candidate requires a separate rating lookup. The model decides which items meet the threshold. | Use the existing batch function `get_ratings_for_products` and apply the threshold in Python or SQL. |
| Medium | Groq receives conversation history and tool results. API failures can interrupt a request. | Limit the history sent, explain data sharing to users and handle provider errors in the UI. |
