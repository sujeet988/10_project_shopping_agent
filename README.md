# AI Shopping Assistant

Search groceries by text or photo, compare customer ratings and place demo orders in SQLite. The app uses Streamlit, LangChain and Groq.

**You need two PowerShell terminals:** one for the FastAPI backend and one for Streamlit. Streamlit sends every chat request to the backend. `reviews_api.py` is an older local script, not the backend.

## First-time setup on Windows

The project was tested with Python 3.13. If you already have the project, open PowerShell in the project folder and skip the clone commands. For a fresh copy, run the following commands from the parent folder.

```powershell
git clone https://github.com/sujeet988/10_project_shopping_agent.git
cd 10_project_shopping_agent
```

### 1. Create and activate the virtual environment

```powershell
python --version
if (-not (Test-Path .\.venv)) { python -m venv .venv }
.\.venv\Scripts\Activate.ps1
```

The prompt should show `(.venv)`. Activate the environment again whenever you open a new terminal.

If PowerShell says **running scripts is disabled**, skip activation. Replace `python` in steps 2 and 3 with `.\.venv\Scripts\python.exe`, complete step 4, then use the [commands without activation](#run-without-activation).

### 2. Install dependencies with pip

```powershell
python -m pip install -r requirements.txt
python -m pip check
```

### 3. Create the SQLite database

```powershell
if (-not (Test-Path .\store.db)) { python setup_db.py }
```

A new store contains 32 products and 102 reviews. Keep the file check in place. Running `setup_db.py` again replaces the sample products and resets all reviews.

### 4. Configure Groq for the shopping assistant

Get a key from the [Groq Console](https://console.groq.com/keys). Create the local configuration file and open it in Notepad.

```powershell
if (-not (Test-Path .\.env)) { Copy-Item .\.env.sample .\.env }
notepad .env
```

Replace the value on the `GROQ_API_KEY` line with your key, save the file and close Notepad.

```dotenv
GROQ_API_KEY=your_groq_api_key_here
```

Only the Groq key is required for the assistant. Keep `.env` private. The reviews API works locally without any key.

## Run the reviews API

From the project folder with the environment active, run this optional check.

```powershell
python reviews_api.py
```

With the sample data, the first result should look like this.

```text
Single product rating:
  Product 1: 4.62 stars (4 reviews)
```

The script also prints batch ratings and returns to the prompt. It runs without an HTTP server or a separate API port.

## Run the app

Start the API in the first terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn shop.api.main:app --reload
```

Then start Streamlit in a second terminal.

```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run app.py --server.address localhost
```

Open [http://localhost:8501](http://localhost:8501) or follow the local URL printed in the terminal. Keep both terminals open while using the app.

- Try **Find organic honey under $15 with a rating of 4 stars or higher.**
- For image search, upload [resources/honey.png](resources/honey.png) and click **Find similar products**.

Groq processes chat requests and images submitted for analysis. Demo orders are saved in `store.db` and involve no payment or shipping.

Press **Ctrl+C** to stop Streamlit. Run `deactivate` to leave an activated virtual environment.

## Run without activation

These commands use the virtual environment directly, even when PowerShell blocks activation. They leave your PowerShell settings unchanged.

```powershell
.\.venv\Scripts\python.exe reviews_api.py
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address localhost
```

For the component diagram, database schema and request flows, see [Project architecture](sytem.md).

## New API version

See [LOCAL_SETUP.md](LOCAL_SETUP.md) for full setup, run and troubleshooting steps.

The `shop/` folder holds the assistant split into API, agent, interfaces and adapters. The Streamlit app uses it through the API.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m uvicorn shop.api.main:app --reload
```

Open [http://localhost:8000/docs](http://localhost:8000/docs) and try `POST /chat`. The API has no sign-in, so keep it on your own machine.
