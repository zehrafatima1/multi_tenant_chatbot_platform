# 🧠 Multi-Tenant AI Chatbot Platform — Architecture

## 📌 Overview

This system is a **SaaS microservice** that allows users to create AI-powered chatbots using website content and upoaded documents.
Users can provide:
- Only URL
- Only documents
- Both
Each chatbot:
- Understands website content (via RAG)
- Uses tools (lead capture, booking, support, suggestions)
- Maintains conversational memory
- Works in a **multi-tenant isolated environment**

---

## 🏗️ High-Level Architecture
        ┌──────────────────────┐
        │   Streamlit UI       │
        │ (Tenant Dashboard)   │
        └─────────┬────────────┘
                  │ REST API
                  ▼
        ┌──────────────────────┐
        │     FastAPI Backend  │
        │  (Core Orchestrator) │
        └─────────┬────────────┘
                  │
  ┌───────────────┼────────────────┐
  ▼               ▼                ▼
  ┌────────────┐ ┌──────────────┐ ┌──────────────┐
  │ Agent      │ │ Ingestion    │ │ Services │
│ (LLM Brain)│ │ Pipeline │ │ (Business) │
└─────┬──────┘ └──────┬───────┘ └──────┬───────┘
      │               │                │
      ▼               ▼                ▼
┌────────────┐ ┌──────────────┐ ┌──────────────┐
│ Tool Layer │ │ Vector DB │ │ PostgreSQL │
│ (Plugins) │ │ (pgvector) │ │ (Relational) │
└────────────┘ └──────────────┘ └──────────────┘
│
▼
┌──────────────┐
│ Redis │
│ (Memory) │
└──────────────┘


---

## 🧩 Core Components

### 1. FastAPI Backend
Acts as the **central orchestrator**:
- Handles API requests
- Routes chat messages to agent
- Manages tenants
- Triggers ingestion pipeline

---

### 2. Agent System (Core Intelligence)

The agent is a **tool-using LLM system** powered by Groq.

#### Responsibilities:
- Understand user queries
- Decide whether to:
  - Answer directly
  - Call a tool
- Maintain conversation flow

#### Tool Calling Loop:
User Input
↓
Build Context (memory + tenant + tools)
↓
LLM decides:
→ Respond directly
→ Call tool (JSON)
↓
Execute Tool
↓
Feed result back to LLM
↓
Final Answer


---

### 3. Tool Architecture (Plugin System)

Each tool is:
- Independent
- Self-contained
- Dynamically registered

#### Base Interface:
name: str
description: str
run(input: dict) -> dict

#### Tools:
- **QnA Tool** → RAG over website content
- **Suggestion Tool** → Recommend products/services
- **Lead Tool** → Capture user info → Postgres
- **Booking Tool** → Schedule via Google Calendar
- **Support Tool** → Create ticket + notify business

---

### 4. Ingestion Pipeline

Supports multiple sources:

- Website
- PDF

#### Flow:
input (url/files)
↓
Clean HTML (remove nav/footer/junk)
↓
Chunk Text (600 tokens, overlap)
↓
Generate Embeddings
↓
Store in pgvector


#### Key Properties:
- Tenant-scoped data
- Async processing (recommended)
- Status tracking (`ingestion_status` table)

---

### 5. Vector Database (pgvector)

Used for **semantic search (RAG)**.

#### Table: `embeddings`
- id
- tenant_id
- content
- embedding (vector)
- source_type
- source_name

#### Features:
- Cosine similarity search
- Top-K retrieval
- Tenant isolation

---

### 6. PostgreSQL (Relational DB)

Stores structured business data.

#### Tables:
- `tenants` → chatbot owners
- `leads` → captured user info
- `tickets` → support requests
- `bookings` → appointments
- `ingestion_status` → pipeline tracking

---

### 7. Redis (Memory Layer)

Used for **short-term conversational memory**.

#### Strategy:
- Session-based (`session_id`)
- Store last N messages
- TTL expiration (auto cleanup)

---

### 8. Streamlit UI (Frontend)

Initial interface for:
- Creating chatbot
- Entering business details
- Choosing color palette
- Chat testing interface

---

## 🔀 Request Flow

### 🧪 Chat Flow
User → /chat API
↓
Load tenant config
↓
Fetch session memory (Redis)
↓
Agent builds context
↓
LLM decides:
→ direct answer
→ tool call
↓
Tool executes
↓
LLM generates final response
↓
Save memory
↓
Return response


---

### 🏗️ Chatbot Creation Flow
User submits form
↓
POST /tenants
↓
Create tenant in DB
↓
POST /ingest (url + files)
↓
Run ingestion pipeline
↓
Store embeddings
↓
Chatbot ready

---

## 🧠 Prompt Strategy

The agent uses structured prompts:

### Includes:
- System role (sales + support bot)
- Tool descriptions
- Conversation history
- Retrieved context (RAG)

### Goals:
- Encourage tool usage
- Avoid hallucination
- Maintain business tone

---

## 🔐 Multi-Tenancy Design

All data is scoped by:
tenant_id

Applied in:
- Vector search
- Database queries
- Tool execution

Ensures:
- Data isolation
- SaaS scalability

---

## ⚙️ Scalability Considerations

- Async ingestion (Celery / background workers later)
- Horizontal scaling of FastAPI
- Redis for shared memory layer
- Connection pooling (Postgres)
- Tool modularity (plug-and-play)

---

## 🧪 Testing Strategy

Start with:
- CLI-based agent test (`test_agent.py`)
- Single tenant
- Static website

Then:
- Add API layer
- Add UI
- Add multi-tenancy

---

## 🚀 Development Approach (IMPORTANT)

### Phase 1:
- Build agent + tool loop
- Test in terminal

### Phase 2:
- Add QnA (RAG)

### Phase 3:
- Add ingestion pipeline

### Phase 4:
- Add tools

### Phase 5:
- Add FastAPI

### Phase 6:
- Add Streamlit UI

---

## 🎯 Design Principles

- Modular over monolithic
- Tools as plugins
- Strict separation of concerns
- Async-first mindset
- Multi-tenant by design
- LLM as orchestrator, not logic holder

---

## 🔮 Future Extensions

- Widget SDK (embed chatbot on sites)
- Webhook integrations
- Analytics dashboard
- Fine-tuned models per tenant
- Custom workflows per business

---

## ✅ Summary

This system is:
- A **tool-augmented AI agent platform**
- Built with **modularity and scalability**
- Designed for **real SaaS deployment**
LLM + Tools + RAG + Memory + Multi-tenancy = Production AI System