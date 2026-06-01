import logging
import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator

router = APIRouter(prefix="/api/chat")
logger = logging.getLogger(__name__)

AMS_URL = os.getenv("AMS_URL", "http://localhost:8080")


class MemoryChatRequest(BaseModel):
  user_id: str
  session_id: str
  message: str

  @field_validator("message")
  @classmethod
  def message_must_not_be_empty(cls, v: str) -> str:
    if not v.strip():
      raise ValueError("message must not be empty")
    return v


async def _ensure_user_and_session(http, user_id: str, session_id: str) -> None:
  # 409 means already exists — safe to ignore in both cases
  await http.post(f"{AMS_URL}/users", json={"user_id": user_id, "name": "Demo User"})
  await http.post(
    f"{AMS_URL}/users/{user_id}/sessions",
    json={"session_id": session_id},
  )


def _format_block_for_prompt(block: dict) -> str | None:
  msg = block.get("message")
  if msg and (msg.get("user_content") or msg.get("assistant_content")):
    return f'User: {msg["user_content"]}\nAssistant: {msg["assistant_content"]}'
  if block.get("fact"):
    return block["fact"]
  if block.get("summary"):
    return block["summary"]
  return None


@router.post("/with-memory")
async def chat_with_memory(req: MemoryChatRequest, request: Request):
  http = request.app.state.http
  openai = request.app.state.openai

  await _ensure_user_and_session(http, req.user_id, req.session_id)

  # ── 1. RECALL: search Couchbase for semantically relevant context ──────────
  recalled_blocks: list[dict] = []
  try:
    recall_resp = await http.post(
      f"{AMS_URL}/users/{req.user_id}/sessions/{req.session_id}/memory/search",
      json={
        "query": req.message,
        "filters": {"session_ids": "all"},
      },
    )
    if recall_resp.status_code == 200:
      recalled_blocks = recall_resp.json().get("memory_blocks", [])
  except Exception:
    logger.warning("Recall failed — continuing without context", exc_info=True)

  # ── 2. INJECT: add recalled context to the system prompt ──────────────────
  system_prompt = "You are a helpful assistant."
  context_snippets = [s for b in recalled_blocks if (s := _format_block_for_prompt(b))]
  if context_snippets:
    joined = "\n---\n".join(context_snippets)
    system_prompt += f"\n\nRelevant context from memory:\n{joined}"

  # ── 3. CALL LLM ────────────────────────────────────────────────────────────
  try:
    response = await openai.chat.completions.create(
      model="gpt-4o-mini",
      messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": req.message},
      ],
    )
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"LLM call failed: {e}") from e

  reply = response.choices[0].message.content

  # ── 4. STORE: save this exchange to Couchbase ─────────────────────────────
  try:
    await http.post(
      f"{AMS_URL}/users/{req.user_id}/sessions/{req.session_id}/memory",
      json={"messages": [{"user_content": req.message, "assistant_content": reply}]},
    )
  except Exception:
    logger.warning("Store failed — reply still returned", exc_info=True)

  return {"reply": reply, "recalled_blocks": recalled_blocks}
