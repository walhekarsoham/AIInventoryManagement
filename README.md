# AI Inventory Management Agent

An AI-powered inventory management system that enables users to manage products, track stock levels, search inventory, and perform stock updates using natural-language conversations.

Built using **Python, FastMCP, MCP, Groq, FastAPI, React, TypeScript, and SQLite**, the application demonstrates how LLM-powered agents can interact with real-world systems through custom MCP tools.

---

## 1. Problem Statement

Traditional inventory management systems require users to navigate dashboards, search through product records, and manually perform database operations.

This project simplifies inventory management through a conversational AI interface.

Users can interact with the system using natural language, such as:

- "Show me all low-stock products."
- "Find products in the Electronics category."
- "What is the current stock of SKU LAP-001?"
- "Update the stock quantity of LAP-001 to 25."
- "Add a new Wireless Mouse with 50 units in stock."

The AI interprets user requests, selects the appropriate MCP tool, executes the operation through the custom MCP server, and returns human-readable results.

**Core principle:** The AI does not directly access the database. All inventory operations are performed through the custom MCP server.

---

## 2. Key Features

### AI-Powered Inventory Management
- Natural-language interaction with inventory data.
- LLM-powered tool selection using Groq.
- Context-aware conversational interactions.
- Dynamic MCP tool discovery and execution.

### Product Management
- Search products by name, SKU, or category.
- Retrieve product, variant, and pricing information.
- Add new products with variants and initial inventory.
- Prevent duplicate SKU entries.

### Stock Management
- Retrieve low-stock products.
- Identify out-of-stock products.
- Check individual SKU stock status.
- Update stock quantities.
- Automatically calculate stock status.

### System Reliability
- SQLite relational database.
- Foreign-key constraints.
- Input validation.
- Parameterized SQL queries.
- Transactional product creation.
- Error handling and structured tool responses.

### User Interface
- React-based conversational interface.
- Real-time chat interaction.
- Loading and error states.
- Structured inventory responses.
- MCP tool execution visibility.

---

## 3. System Architecture

The application follows a modular architecture that separates the frontend, AI orchestration, MCP communication, business logic, and database operations.

```mermaid
flowchart TD
    USER[User]

    subgraph FRONTEND["Frontend Layer"]
        UI[React + TypeScript + Vite]
    end

    subgraph BACKEND["Backend Layer"]
        API[FastAPI]
        ORCH[Groq AI Orchestrator]
        CLIENT[MCP Client]
    end

    subgraph MCP["MCP Layer"]
        SERVER[Custom FastMCP Server]
        TOOLS[Inventory MCP Tools]
        SERVICE[Inventory Service]
    end

    subgraph DATABASE["Database Layer"]
        DB[(SQLite Database)]
    end

    USER --> UI
    UI -->|HTTP REST| API
    API --> ORCH
    ORCH <-->|LLM Tool Calling| GROQ[Groq API]
    ORCH --> CLIENT
    CLIENT <-->|MCP Protocol - stdio| SERVER
    SERVER --> TOOLS
    TOOLS --> SERVICE
    SERVICE --> DB
```

### Architecture Components

| Component | Responsibility |
|---|---|
| React + Vite | User interface and conversational interaction |
| FastAPI | HTTP API and backend orchestration |
| Groq API | Natural-language understanding and tool selection |
| MCP Client | Discovers and invokes MCP tools |
| FastMCP Server | Exposes inventory functionality through MCP |
| Inventory Service | Implements inventory business logic |
| SQLite | Persistent inventory storage |

### Request Execution Flow

1. The user submits a natural-language message through the React interface.
2. React sends the request to the FastAPI backend.
3. FastAPI forwards the conversation to the Groq LLM.
4. The orchestrator discovers available MCP tools and provides their schemas to Groq.
5. Groq determines which tool should be executed.
6. FastAPI validates the requested tool and its arguments.
7. The MCP client invokes the selected tool through stdio transport.
8. The FastMCP server executes the corresponding inventory service operation.
9. The inventory service interacts with SQLite.
10. The tool result is returned to the Groq orchestrator.
11. Groq generates a natural-language response.
12. FastAPI returns the response to React.

---

## 4. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11+ | Backend development |
| FastAPI | REST API and orchestration |
| FastMCP 2.x | Custom MCP server |
| MCP Python SDK | MCP client-server communication |
| Groq API | LLM inference and tool calling |
| SQLite | Relational database |
| React | Frontend development |
| TypeScript | Frontend type safety |
| Vite | Frontend development server and build |
| pytest | Backend testing |

---

## 5. Project Structure

```text
AIInventoryManagement/
│
├── app/
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── mcp_client.py
│   │   └── groq_orchestrator.py
│   │
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py
│   │   ├── schema.sql
│   │   ├── init_db.py
│   │   └── seed.py
│   │
│   ├── services/
│   │   ├── __init__.py
│   │   └── inventory_service.py
│   │
│   ├── tools/
│   │   ├── __init__.py
│   │   └── inventory_tools.py
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   └── validators.py
│   │
│   └── server.py
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── types/
│   │   ├── App.tsx
│   │   └── main.tsx
│   │
│   ├── package.json
│   ├── vite.config.ts
│   └── index.html
│
├── tests/
│   ├── test_database.py
│   ├── test_inventory_service.py
│   ├── test_mcp_tools.py
│   ├── test_api.py
│   └── test_orchestrator.py
│
├── data/
│   └── inventory.db
│
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## 6. Database Design

The application uses SQLite with four relational tables.

### Entity Relationship Diagram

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

### Table Descriptions

**Categories**
- Stores product categories.
- Each category can contain multiple products.

**Products**
- Stores product information.
- References its associated category.

**ProductVariants**
- Stores product variants and SKU information.
- Each product can have multiple variants.

**Inventory**
- Stores stock quantity and reorder level.
- Each variant has one inventory record.

### Database Constraints

- Primary-key constraints.
- Foreign-key relationships.
- Unique SKU values.
- Unique inventory variant references.
- NOT NULL constraints for required fields.
- Non-negative price, quantity, and reorder level.
- SQLite foreign-key enforcement.

### Stock Classification Rules

| Stock condition | Business rule |
|---|---|
| Out of Stock | quantity = 0 |
| Low Stock | 0 < quantity <= reorder_level |
| Available | quantity > reorder_level |

Stock status is calculated dynamically from inventory quantity and reorder level.

---

## 7. MCP Tools

The custom FastMCP server exposes four inventory management tools.

### 1. search_products

Searches products using product names, descriptions, variants, SKUs, or category filters.

Example:

```json
{
  "query": "Wireless Mouse"
}
```

Returns matching product details, variants, SKU, price, quantity, and stock status.

### 2. get_stock_status

Retrieves inventory information according to stock status.

Supported status filters:

- `low_stock`
- `out_of_stock`
- `all`

Example:

```json
{
  "status": "low_stock"
}
```

Returns matching products with quantities and reorder levels.

### 3. update_stock

Updates the absolute stock quantity of an existing product variant using its SKU.

Example:

```json
{
  "sku": "LAP-001",
  "quantity": 25
}
```

The operation sets the new quantity to 25 rather than incrementing the existing quantity.

### 4. add_product

Creates a new product, variant, and inventory record.

Example:

```json
{
  "category_name": "Electronics",
  "product_name": "Wireless Mouse",
  "description": "Wireless optical mouse",
  "sku": "MOU-101",
  "variant_name": "Black",
  "price": 799,
  "quantity": 50,
  "reorder_level": 10
}
```

The operation uses a database transaction to maintain data consistency.

---

## 8. Installation and Setup

### Prerequisites

Install the following:

- Python 3.11 or higher.
- Node.js and npm.
- Git.
- A Groq API key.

### Step 1: Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>

cd AIInventoryManagement
```

### Step 2: Create a Python Virtual Environment

Windows PowerShell:

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1
```

### Step 3: Install Backend Dependencies

```powershell
python -m pip install --upgrade pip

pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Create a `.env` file:

```powershell
Copy-Item .env.example .env
```

Add your Groq API key:

```env
GROQ_API_KEY=your_groq_api_key

GROQ_MODEL=openai/gpt-oss-120b
```

The model setting can be changed to another Groq-supported model with tool-calling capabilities.

**Security:** Never expose your Groq API key in frontend code or commit your `.env` file to GitHub.

### Step 5: Initialize the Database

Run:

```powershell
python -m app.database.init_db
```

### Step 6: Insert Sample Data

```powershell
python -m app.database.seed
```

The seed script inserts sample categories, products, variants, and inventory records.

It is designed to support repeatable execution without creating duplicate records.

---

## 9. Running the Application

The application has two main processes: the FastAPI backend and React frontend.

The FastAPI backend manages the MCP client lifecycle and launches the MCP server as a subprocess.

### Terminal 1: Start FastAPI Backend

From the project root:

```powershell
uvicorn app.api.main:app --reload --port 8000
```

Backend URL:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

Health endpoint:

```text
http://127.0.0.1:8000/api/health
```

Chat endpoint:

```text
http://127.0.0.1:8000/api/chat
```

### Terminal 2: Start React Frontend

Open another terminal:

```powershell
cd frontend

npm install

npm run dev
```

Open the local URL displayed by Vite, typically:

```text
http://localhost:5173
```

The frontend communicates with FastAPI through the configured Vite API proxy.

---

## 10. API Endpoints

### Health Check

```http
GET /api/health
```

Checks backend availability and reports the MCP tools discovered by the backend.

### Chat Endpoint

```http
POST /api/chat
```

Example request:

```json
{
  "message": "Show me all low-stock products",
  "conversation_id": null
}
```

Example follow-up request:

```json
{
  "message": "Update the stock of LAP-001 to 25",
  "conversation_id": "existing-conversation-id"
}
```

The backend returns the AI-generated response, conversation identifier, and structured tool execution information according to its response schema.

---

## 11. Example Natural-Language Queries

Try the following queries in the AI Inventory Assistant:

### Product Search

- Find products containing mouse.
- Search for SKU LAP-001.
- Show products in the Electronics category.
- Find all available keyboards.

### Stock Monitoring

- Show all low-stock products.
- Which products are out of stock?
- Show me all inventory records.
- Check the stock status of SKU MOU-101.

### Stock Updates

- Set the stock quantity of LAP-001 to 25.
- Update the inventory of MOU-101 to 100.

### Product Creation

- Add a wireless mouse under Electronics with SKU MOU-101, price 799, quantity 50, and reorder level 10.

The AI should select the appropriate MCP tool, execute the database operation, and return the result in natural language.

---

## 12. Testing

The project uses pytest for backend testing.

Run all tests from the project root:

```powershell
pytest
```

### Recommended Test Coverage

| Test area | Validation |
|---|---|
| Database | Table creation and relationships |
| Database constraints | Unique SKU and foreign keys |
| Seeding | Repeatable sample-data insertion |
| Product search | Name, SKU, and category searches |
| Stock management | Low-stock and out-of-stock filtering |
| Stock updates | Correct quantity persistence |
| Product creation | Product, variant, and inventory creation |
| MCP tools | Tool registration and invocation |
| FastAPI | Chat and health endpoints |
| Groq orchestration | Tool selection and tool-result handling |

### Frontend Production Build

```powershell
cd frontend

npm run build
```

Verify that the build completes successfully.

---

## 13. Security and Reliability

The application follows these engineering practices:

- Parameterized SQL queries to prevent SQL injection.
- Input validation before executing inventory operations.
- Unique constraints to prevent duplicate SKUs.
- Foreign-key enforcement for relational integrity.
- Database transactions for multi-record product creation.
- Server-side environment variable management.
- MCP tool allowlisting before execution.
- Error handling for invalid and unavailable inventory records.
- Diagnostic logging to stderr for stdio MCP communication.

---

## 14. Future Improvements

Potential extensions include:

- Inventory transaction history.
- Stock movement tracking.
- Multiple warehouse management.
- Purchase order management.
- Automated reorder recommendations.
- Role-based access control.
- Product analytics and inventory dashboards.
- Support for additional MCP-compatible AI clients.

These are future enhancements and are not required for the core assignment.

---

## 15. Project Objectives

This project demonstrates practical implementation of:

1. Custom Model Context Protocol server development.
2. LLM-powered function and tool calling.
3. AI agent orchestration using Groq.
4. Database-driven business logic.
5. Integration of MCP clients and servers.
6. REST API development using FastAPI.
7. Full-stack application development using React.
8. Input validation, error handling, and database integrity.

---

## 16. Author

**AI Inventory Management Agent**

Developed as a technical challenge demonstrating AI-native product engineering, MCP-based tool orchestration, and full-stack application development.

**Technologies:** Python | FastMCP | MCP | Groq | FastAPI | React | TypeScript | SQLite

---

