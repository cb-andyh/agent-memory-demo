# Agent Memory Demo

A side-by-side chat demo showing the difference between a stateless LLM and one augmented with persistent, semantically-searchable memory backed by Couchbase.

## Services

| Service | Description | Port |
|---|---|---|
| Couchbase | Vector database (Docker) | 8091 |
| Backend | FastAPI API server | 8000 |
| Frontend | Next.js web app | 3000 |
| AgentMemory Server | Memory API (separate) | 8080 |

## Prerequisites

- Docker Desktop
- Python 3.12+
- Node.js 18+
- OpenAI API key

## Setup

### 1. Start Couchbase

```bash
docker-compose up -d
```

Once running, open **http://localhost:8091** and complete cluster setup:

1. Click **Setup New Cluster**
2. Set username `admin` and password `AgentDemo1!`
3. Accept terms → **Finish With Defaults**
4. Go to **Buckets** → **Add Bucket**, name it `ams`

### 2. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Copy and configure the environment file:

```bash
cp .env-sample .env
```

Set `OPENAI_API_KEY` in `.env`, then start the server:

```bash
uvicorn main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000**.

## Notes

- **Chat — No Memory** works immediately after setup.
- **Chat — With Memory** requires the AgentMemory Server running on `localhost:8080`. See `AMS_URL` in `backend/.env`.
