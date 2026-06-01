import os
from contextlib import asynccontextmanager

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import AsyncOpenAI

import chat_no_memory
import chat_with_memory
import memory_search

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
  app.state.openai = AsyncOpenAI(api_key=os.environ["OPENAI_API_KEY"])
  app.state.http = httpx.AsyncClient()
  yield
  await app.state.http.aclose()


app = FastAPI(title="Agent Memory Demo API", lifespan=lifespan)

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

app.include_router(chat_no_memory.router)
app.include_router(chat_with_memory.router)
app.include_router(memory_search.router)


@app.get("/health")
async def health():
  return {"status": "ok"}
