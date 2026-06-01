from unittest.mock import AsyncMock, MagicMock

import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

from main import app

AMS = "http://localhost:8080"
USER = "demo-user-001"
SESSION = "session-abc"
AGENT = "chat-with-memory"


@pytest.fixture
def client():
  with TestClient(app) as c:
    yield c


@pytest.fixture
def mock_openai(monkeypatch):
  mock = AsyncMock()
  mock.chat.completions.create.return_value = MagicMock(
    choices=[MagicMock(message=MagicMock(content="I remember you like hiking."))]
  )
  app.state.openai = mock
  return mock


def _memory_block(block_id="block-abc123"):
  return {
    "block_id": block_id,
    "user_id": USER,
    "session_id": SESSION,
    "message": {"user_content": "I love hiking", "assistant_content": "Great!"},
    "fact": None,
    "ingested_at": "2026-01-01T00:00:00",
    "status": "ready",
  }


# --- happy path ---

@respx.mock
def test_chat_with_memory_returns_reply_and_blocks(client, mock_openai):
  respx.post(f"{AMS}/users").mock(return_value=Response(201, json={"user_id": USER}))
  respx.post(f"{AMS}/users/{USER}/sessions").mock(
    return_value=Response(201, json={"session_id": SESSION})
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(200, json={"memory_blocks": [_memory_block()], "count": 1})
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory").mock(
    return_value=Response(201, json={"accepted_block_ids": ["block-abc123"]})
  )

  response = client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": "What do you know?"},
  )

  assert response.status_code == 200
  data = response.json()
  assert data["reply"] == "I remember you like hiking."
  assert len(data["recalled_blocks"]) == 1
  assert data["recalled_blocks"][0]["block_id"] == "block-abc123"


@respx.mock
def test_chat_with_memory_injects_context_into_prompt(client, mock_openai):
  respx.post(f"{AMS}/users").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(200, json={"memory_blocks": [_memory_block()], "count": 1})
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory").mock(return_value=Response(201))

  client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": "What do I like?"},
  )

  call_kwargs = mock_openai.chat.completions.create.call_args.kwargs
  system_content = next(
    m["content"] for m in call_kwargs["messages"] if m["role"] == "system"
  )
  assert "I love hiking" in system_content


@respx.mock
def test_chat_with_memory_uses_cross_session_recall(client, mock_openai):
  respx.post(f"{AMS}/users").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions").mock(return_value=Response(201))
  search_url = f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search"
  search_route = respx.post(search_url).mock(
    return_value=Response(200, json={"memory_blocks": [], "count": 0})
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory").mock(return_value=Response(201))

  client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": "Hello"},
  )

  search_body = search_route.calls[0].request.content
  import json
  body = json.loads(search_body)
  assert body["filters"]["session_ids"] == "all"


# --- graceful degradation ---

@respx.mock
def test_recall_failure_does_not_break_chat(client, mock_openai):
  respx.post(f"{AMS}/users").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(500)
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory").mock(return_value=Response(201))

  response = client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": "Hello"},
  )

  assert response.status_code == 200
  assert response.json()["recalled_blocks"] == []


@respx.mock
def test_store_failure_does_not_break_chat(client, mock_openai):
  respx.post(f"{AMS}/users").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(200, json={"memory_blocks": [], "count": 0})
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory").mock(
    return_value=Response(500)
  )

  response = client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": "Hello"},
  )

  assert response.status_code == 200
  assert "reply" in response.json()


@respx.mock
def test_user_already_exists_409_is_handled(client, mock_openai):
  respx.post(f"{AMS}/users").mock(return_value=Response(409))
  respx.post(f"{AMS}/users/{USER}/sessions").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(200, json={"memory_blocks": [], "count": 0})
  )
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory").mock(return_value=Response(201))

  response = client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": "Hello"},
  )

  assert response.status_code == 200


# --- validation ---

def test_chat_with_memory_requires_user_id(client, mock_openai):
  response = client.post(
    "/api/chat/with-memory",
    json={"session_id": SESSION, "message": "Hello"},
  )
  assert response.status_code == 422


def test_chat_with_memory_requires_session_id(client, mock_openai):
  response = client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "message": "Hello"},
  )
  assert response.status_code == 422


def test_chat_with_memory_rejects_empty_message(client, mock_openai):
  response = client.post(
    "/api/chat/with-memory",
    json={"user_id": USER, "session_id": SESSION, "message": ""},
  )
  assert response.status_code == 422
