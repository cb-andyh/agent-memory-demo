from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client():
  with TestClient(app) as c:
    yield c


@pytest.fixture
def mock_openai(monkeypatch):
  mock = AsyncMock()
  mock.chat.completions.create.return_value = MagicMock(
    choices=[MagicMock(message=MagicMock(content="Hello! How can I help?"))]
  )
  app.state.openai = mock
  return mock


def test_chat_no_memory_returns_reply(client, mock_openai):
  response = client.post("/api/chat/no-memory", json={"message": "Hi there"})
  assert response.status_code == 200
  assert response.json()["reply"] == "Hello! How can I help?"


def test_chat_no_memory_calls_openai_with_message(client, mock_openai):
  client.post("/api/chat/no-memory", json={"message": "What is 2+2?"})
  call_kwargs = mock_openai.chat.completions.create.call_args.kwargs
  messages = call_kwargs["messages"]
  assert any(m["role"] == "user" and m["content"] == "What is 2+2?" for m in messages)


def test_chat_no_memory_requires_message_field(client, mock_openai):
  response = client.post("/api/chat/no-memory", json={})
  assert response.status_code == 422


def test_chat_no_memory_rejects_empty_message(client, mock_openai):
  response = client.post("/api/chat/no-memory", json={"message": ""})
  assert response.status_code == 422


def test_chat_no_memory_openai_error_returns_500(client, monkeypatch):
  mock = AsyncMock()
  mock.chat.completions.create.side_effect = Exception("OpenAI unavailable")
  app.state.openai = mock
  response = client.post("/api/chat/no-memory", json={"message": "Hello"})
  assert response.status_code == 500
