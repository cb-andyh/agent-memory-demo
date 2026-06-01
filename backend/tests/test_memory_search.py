import pytest
import respx
from fastapi.testclient import TestClient
from httpx import Response

from main import app

AMS = "http://localhost:8080"
USER = "demo-user-001"
SESSION = "session-abc"


@pytest.fixture
def client():
  with TestClient(app) as c:
    yield c


def _block(block_id="block-abc123", session_id=SESSION):
  return {
    "block_id": block_id,
    "user_id": USER,
    "session_id": session_id,
    "message": {"user_content": "I love hiking", "assistant_content": "Great choice!"},
    "fact": None,
    "ingested_at": "2026-01-01T00:00:00",
    "status": "ready",
    "rel_score": 0.95,
  }


def _mock_ensure(user=USER, session=SESSION):
  respx.post(f"{AMS}/users").mock(return_value=Response(201))
  respx.post(f"{AMS}/users/{user}/sessions").mock(return_value=Response(201))


@respx.mock
def test_memory_search_returns_blocks(client):
  _mock_ensure()
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(200, json={"memory_blocks": [_block()], "count": 1})
  )

  response = client.post(
    "/api/memory/search",
    json={"user_id": USER, "session_id": SESSION, "query": "hiking"},
  )

  assert response.status_code == 200
  data = response.json()
  assert data["count"] == 1
  assert data["memory_blocks"][0]["block_id"] == "block-abc123"


@respx.mock
def test_memory_search_cross_session_by_default(client):
  _mock_ensure()
  search_route = respx.post(
    f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search"
  ).mock(return_value=Response(200, json={"memory_blocks": [], "count": 0}))

  client.post(
    "/api/memory/search",
    json={"user_id": USER, "session_id": SESSION, "query": "diet"},
  )

  import json
  body = json.loads(search_route.calls[0].request.content)
  assert body["filters"]["session_ids"] == "all"


@respx.mock
def test_memory_search_empty_results_returns_empty_list(client):
  _mock_ensure()
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(200, json={"memory_blocks": [], "count": 0})
  )

  response = client.post(
    "/api/memory/search",
    json={"user_id": USER, "session_id": SESSION, "query": "nothing here"},
  )

  assert response.status_code == 200
  assert response.json() == {"memory_blocks": [], "count": 0}


@respx.mock
def test_memory_search_ams_error_returns_502(client):
  _mock_ensure()
  respx.post(f"{AMS}/users/{USER}/sessions/{SESSION}/memory/search").mock(
    return_value=Response(500)
  )

  response = client.post(
    "/api/memory/search",
    json={"user_id": USER, "session_id": SESSION, "query": "hiking"},
  )

  assert response.status_code == 502


def test_memory_search_requires_query(client):
  response = client.post(
    "/api/memory/search",
    json={"user_id": USER, "session_id": SESSION},
  )
  assert response.status_code == 422


def test_memory_search_rejects_blank_query(client):
  response = client.post(
    "/api/memory/search",
    json={"user_id": USER, "session_id": SESSION, "query": "  "},
  )
  assert response.status_code == 422
