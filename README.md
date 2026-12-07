# Task API and MCP Server

The Task API stores reminders in the local SQLite file `tasks.db`. FastAPI and Pydantic handle the API and validation. Uvicorn runs the service.

## Local setup

Run these commands from this `assets` folder:

```bash
uv sync --locked
uv run pytest test_api.py -v
```

The tests are the cheap gate. Run them before starting Ollama or the full evaluation suite.

Methods:

| Method | Endpoint           | Description         |
| ------ | ------------------ | ------------------- |
| GET    | `/tasks`           | Get all tasks       |
| POST   | `/tasks`           | Create a new task   |
| GET    | `/tasks/{task_id}` | Get a task by ID    |
| PUT    | `/tasks/{task_id}` | Update a task by ID |
| DELETE | `/tasks/{task_id}` | Delete a task by ID |

Start the API from this folder:

```bash
uv run api/app.py
```

## Custom MCP Client using Ollama and LangChain

A LangChain-based MCP client that connects to the task manager server using a local Ollama model.

Requirements:

- Ollama with a local model that supports tool calling (the default is `llama3.2:3b`; to use a larger model, change `MODEL` in `mcp_client/mcp_cli.py`)
- Task API at `http://localhost:8000`
- completed MCP server and client TODOs

## DeepEval Test Suite

The `llm_app_evals` exercise adds `test_mcp.py` to this folder. Its setup steps are in that exercise's README.

Expected service errors:

- `Connection refused` from port 8000: the Task API is not ready.
- `Connection refused` from port 11434: Ollama is not ready.
- `model not found`: pull the model named in the code, or change the code to one you have.
- Import errors, invalid paths, and test tracebacks are code or configuration failures.
