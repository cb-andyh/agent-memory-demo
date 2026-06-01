from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, field_validator

router = APIRouter(prefix="/api/chat")


class ChatRequest(BaseModel):
  message: str

  @field_validator("message")
  @classmethod
  def message_must_not_be_empty(cls, v: str) -> str:
    if not v.strip():
      raise ValueError("message must not be empty")
    return v


@router.post("/no-memory")
async def chat_no_memory(req: ChatRequest, request: Request):
  try:
    response = await request.app.state.openai.chat.completions.create(
      model="gpt-4o-mini",
      messages=[
        {"role": "system", "content": "You are a helpful assistant."},
        {"role": "user", "content": req.message},
      ],
    )
  except Exception as e:
    raise HTTPException(status_code=500, detail=f"LLM call failed: {e}") from e

  return {"reply": response.choices[0].message.content}
