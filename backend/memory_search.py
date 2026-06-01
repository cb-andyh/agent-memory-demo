import logging
import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator

router = APIRouter(prefix="/api/memory")
logger = logging.getLogger(__name__)

AMS_URL = os.getenv("AMS_URL", "http://localhost:8080")


class MemorySearchRequest(BaseModel):
  user_id: str
  session_id: str
  query: str

  @field_validator("query")
  @classmethod
  def query_must_not_be_blank(cls, v: str) -> str:
    if not v.strip():
      raise ValueError("query must not be blank")
    return v


@router.post("/search")
async def search_memory(req: MemorySearchRequest, request: Request):
  http = request.app.state.http

  # Ensure user and session exist so search works even before first chat message
  await http.post(
    f"{AMS_URL}/users", json={"user_id": req.user_id, "name": "Demo User"}
  )
  await http.post(
    f"{AMS_URL}/users/{req.user_id}/sessions",
    json={"session_id": req.session_id},
  )

  try:
    resp = await http.post(
      f"{AMS_URL}/users/{req.user_id}/sessions/{req.session_id}/memory/search",
      json={
        "query": req.query,
        "filters": {"session_ids": "all"},
      },
    )
  except Exception as e:
    raise HTTPException(status_code=502, detail=f"AMS unreachable: {e}") from e

  if resp.status_code != 200:
    raise HTTPException(status_code=502, detail="AMS search failed")

  data = resp.json()
  return {
    "memory_blocks": data.get("memory_blocks", []),
    "count": data.get("count", 0),
  }
