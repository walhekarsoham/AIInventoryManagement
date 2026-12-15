# AI Inventory Management Agent

AI Inventory Management Agent is a compact inventory assistant built for a
technical challenge. Users can ask natural-language questions, inspect stock,
update quantities, and add products through a React interface. The FastAPI
backend orchestrates Groq tool calling and communicates with a local FastMCP
server over stdio. The MCP server is the only application layer that accesses
SQLite.

## Problem statement

Inventory data is often spread across product records, variants, and stock
tables. This project provides a small, understandable interface for common
inventory operations without exposing database access to the AI orchestration
or frontend layers.

The design is intentionally sized for a 120-minute technical challenge:
SQLite, four core tables, four MCP tools, a bounded in-memory conversation
store, and a simple React client.

## Features

- Natural-language inventory queries through Groq tool calling.
- Product and SKU search, including optional category filtering.
- Available, low-stock, and out-of-stock status calculation.
- Absolute stock quantity updates with non-negative validation.
- Product creation with one variant and an initial inventory record.
- Dynamically discovered MCP tools through the MCP Python SDK.
- SQLite foreign-key, uniqueness, and non-negative value constraints.
- Repeatable sample-data seeding without duplicate records.
- FastAPI `/api/chat` and `/api/health` endpoints.
- React + Vite chat interface with readable structured inventory results.

## Architecture

```mermaid
flowchart LR
    UI[React + Vite frontend] -->|POST /api/chat| API[FastAPI orchestration layer]
    API --> GROQ[Groq chat completions]
    API -->|MCP SDK over stdio| MCP[FastMCP inventory server]
    MCP --> TOOLS[Four MCP tool definitions]
    TOOLS --> SERVICE[InventoryService]
    SERVICE --> DB[(SQLite inventory.db)]
    INIT[init_db.py] --> DB
    SEED[seed.py] --> DB
```

### Request flow

1. The frontend sends a natural-language message to FastAPI.
2. FastAPI discovers the MCP tool definitions and converts them to Groq
   function schemas.
3. Groq selects one or more tools and returns their arguments.
4. FastAPI validates the selected tool against the discovered allowlist and
   calls it through the MCP Python SDK.
5. The FastMCP server delegates to `InventoryService`, which performs the
   database operation.
6. Tool results are sent back to Groq for the final response.
7. FastAPI returns the final response and structured tool results to the
   frontend.

## Technology stack

- **Python 3.11+**
- **FastAPI** and **Uvicorn** for the HTTP API
- **FastMCP 2.x** for the local MCP server
- **MCP Python SDK** provided through FastMCP dependencies
- **Groq Python SDK** for tool-calling orchestration
- **SQLite** for local persistence
- **React, TypeScript, and Vite** for the frontend
- **pytest** for automated tests

## Project structure

```text
AIInventoryManagement/
├── app/
│   ├── api/
│   │   ├── groq_orchestrator.py  # Groq tool-calling loop
│   │   ├── main.py               # FastAPI app and routes
│   │   ├── mcp_client.py         # MCP SDK stdio client lifecycle
│   │   └── models.py             # API request/response models
│   ├── database/
│   │   ├── connection.py         # SQLite connections and paths
│   │   ├── init_db.py            # Schema initialization command
│   │   ├── schema.sql            # Four-table schema and constraints
│   │   └── seed.py               # Repeatable sample data
│   ├── services/
│   │   └── inventory_service.py  # Inventory business logic and queries
│   ├── tools/
│   │   └── inventory_tools.py    # FastMCP tool definitions
│   ├── utils/
│   │   └── validators.py         # Shared validation helpers
│   └── server.py                 # FastMCP server construction
├── frontend/                     # React + Vite client
├── tests/                        # Database, service, MCP, API, and orchestration tests
├── data/                         # Local SQLite files; ignored by Git
├── main.py                       # stdio MCP server entry point
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

## Database schema and relationships

The schema is defined in [`app/database/schema.sql`](./app/database/schema.sql)
and contains exactly four tables:

```mermaid
erDiagram
    Categories ||--o{ Products : contains
    Products ||--o{ ProductVariants : has
    ProductVariants ||--|| Inventory : tracks

    Categories {
        INTEGER category_id PK
        TEXT category_name UK
    }
    Products {
        INTEGER product_id PK
        INTEGER category_id FK
        TEXT product_name
        TEXT description
    }
    ProductVariants {
        INTEGER variant_id PK
        INTEGER product_id FK
        TEXT sku UK
        TEXT variant_name
        REAL price
    }
    Inventory {
        INTEGER inventory_id PK
        INTEGER variant_id FK_UK
        INTEGER quantity
        INTEGER reorder_level
    }
```

Constraints include:

- Foreign-key enforcement enabled for SQLite connections.
- Unique category names, SKUs, product/category pairs, and inventory variants.
- `NOT NULL` constraints on required identifiers and business fields.
- Non-negative `price`, `quantity`, and `reorder_level` checks.

Stock status is calculated as:

- `out_of_stock`: `quantity == 0`
- `low_stock`: `0 < quantity <= reorder_level`
- `available`: `quantity > reorder_level`

## MCP tools

The tools are registered in [`app/tools/inventory_tools.py`](./app/tools/inventory_tools.py)
and delegate to [`InventoryService`](./app/services/inventory_service.py).

| Tool | Responsibility |
| --- | --- |
| `search_products` | Search product names, descriptions, variants, or SKUs, with an optional exact category filter. |
| `get_stock_status` | Return the quantity, reorder level, and calculated status for an exact SKU. |
| `update_stock` | Set the absolute quantity for an exact SKU; quantity must be non-negative. |
| `add_product` | Create a product, one variant, and its initial inventory record. |

## Installation

From the repository root on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For the frontend:

```powershell
cd frontend
npm install
```

## Environment configuration

Create a local environment file from [`.env.example`](./.env.example):

```powershell
Copy-Item .env.example .env
```

Set `GROQ_API_KEY` in `.env`. The key is loaded by the backend only and is
never sent to the React frontend or the child MCP server process. You can
override the model with `GROQ_MODEL`; the default is
`openai/gpt-oss-120b`.

Never commit `.env` or real API keys.

## Database initialization

Schema creation and sample-data seeding are intentionally separate:

```powershell
python -m app.database.init_db
python -m app.database.seed
```

The default database is `data/inventory.db`. To use another SQLite file:

```powershell
python -m app.database.init_db --database data/test_inventory.db
python -m app.database.seed --database data/test_inventory.db
```

The seed command is repeatable and uses conflict-safe inserts.

## Run the MCP server

The MCP server uses stdio transport, which is suitable for Claude Desktop and
for the FastAPI MCP client:

```powershell
python main.py
```

The server writes diagnostics to stderr so stdout remains available for MCP
messages. It registers the four inventory tools dynamically through FastMCP.

## Run the FastAPI backend

```powershell
uvicorn app.api.main:app --reload --port 8000
```

Useful endpoints:

```text
GET  http://127.0.0.1:8000/api/health
POST http://127.0.0.1:8000/api/chat
```

Example request:

```json
{
  "message": "Show low-stock products",
  "conversation_id": null
}
```

Use the returned `conversation_id` for follow-up messages. The API also
exposes `/api/health`, which reports the tools dynamically discovered from the
MCP server.

## Run the React frontend

Start the backend first, then in a second terminal:

```powershell
cd frontend
npm run dev
```

Open the Vite URL shown in the terminal, usually `http://localhost:5173`.
The Vite configuration proxies `/api` requests to the FastAPI backend.

Create a production build with:

```powershell
npm run build
```

## Claude Desktop configuration

Claude Desktop launches the stdio MCP server directly. Edit the Claude Desktop
configuration file on Windows, normally:

```text
%APPDATA%\Claude\claude_desktop_config.json
```

Use the absolute Python executable from the project virtual environment and
the absolute path to [`main.py`](./main.py):

```json
{
  "mcpServers": {
    "ai-inventory": {
      "command": "C:\\Users\\DELL\\OneDrive\\Desktop\\InventoryManagementAI\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\Users\\DELL\\OneDrive\\Desktop\\InventoryManagementAI\\main.py"
      ]
    }
  }
}
```

Adjust the paths if the repository or virtual environment is in a different
location. Restart Claude Desktop completely after saving the file. Verify the
connection by checking that `search_products`, `get_stock_status`,
`update_stock`, and `add_product` are available in the Claude tool list.

## Example natural-language queries

- `Find products containing mouse.`
- `Search the Electronics category for keyboards.`
- `Show the stock status for SKU WM-BLK.`
- `Which variants are low stock?`
- `Which products are out of stock?`
- `Set the quantity for WM-WHT to 12.`
- `Add a black ceramic mug in Home Appliances with SKU MUG-BLK, price 14.99, quantity 20, and reorder level 5.`

## Testing

Run the Python test suite from the repository root:

```powershell
pytest
```

The tests cover database constraints, repeatable seeding, validators,
inventory services, MCP tool registration, API behavior, MCP client
orchestration, context preservation, and multiple Groq tool calls.

Run the frontend type-check and production build:

```powershell
cd frontend
npm run build
```

## Public-repository hygiene

The repository ignores:

- `.env` files and secret material
- Python virtual environments and caches
- SQLite database files under `data/`
- pytest, coverage, and build output
- Node modules and Vite output
- common IDE and operating-system metadata

Before publishing, review `git status --ignored`, confirm no real credentials
are staged, and commit only source code, tests, configuration templates, and
documentation.
#   A I I n v e n t o r y M a n a g e m e n t  
 