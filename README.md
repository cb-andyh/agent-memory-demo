# Agent Memory Demo

This repository is a hands-on lab demonstration showing how to add persistent agentic memory to an LLM application using Couchbase as a backend.

## Architecture
- **Backend:** FastAPI (Python) using direct REST requests to the `agentmem` server.
- **Frontend:** Next.js (React) with a transparency panel showing recalled context.

## Prerequisites
1. **AgentMem Server:** Ensure the `agentmem` server is running (usually on `http://localhost:8080`).
2. **OpenAI API Key:** You'll need an `OPENAI_API_KEY`.

## Setup

### 0. Database & AgentMemory Server (Docker)
The easiest way to get started is using Docker to run both Couchbase and the AgentMemory server.

1. Ensure you have an `OPENAI_API_KEY` in your environment.
2. Run the compose file:
   ```bash
   export OPENAI_API_KEY=sk-...
   docker-compose up -d
   ```
3. **Couchbase Setup:**
   - Visit `http://localhost:8091`.
   - Login with `Administrator` / `password`.
   - Create a bucket named `ams`.
   - Create a Primary Index (for testing): `CREATE PRIMARY INDEX ON ams;` in the Query Workbench.
   - Note: In a real app, AgentMemory will manage its own FTS indexes.

### 1. Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the `backend` folder:
```env
OPENAI_API_KEY=sk-...
AMS_URL=http://localhost:8080
```

Start the backend:
```bash
uvicorn main:app --reload
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000` to start the demo.

## Lab Guide: The "Aha" Moment

1. **Standard Mode:**
   - Chat with the assistant. Tell it something personal: *"I'm planning a trip to Tokyo in October."*
   - Clear the session or refresh.
   - Ask: *"When am I going to Tokyo?"* -> The model won't know because it lacks long-term memory.

2. **Agent Memory Mode:**
   - Switch to **Agent Memory** mode.
   - Ask the same question: *"I'm planning a trip to Tokyo in October."*
   - Observe the "Recalled Context" panel on the right.
   - Start a new session or refresh.
   - Ask: *"When am I going to Tokyo?"*
   - **The Aha Moment:** The model now correctly identifies October because it recalled the previous conversation from Couchbase.

3. **Manual Injection:**
   - Use the "Seed Memory" panel to manually inject a fact: *"User is allergic to peanuts."*
   - Ask the chat: *"What should I avoid eating?"*
   - Observe the immediate relevance gain from injected memory.
