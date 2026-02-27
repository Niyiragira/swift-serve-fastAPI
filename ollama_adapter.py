from __future__ import annotations

import os
import logging
import subprocess
from typing import Any, Dict

import httpx
from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ollama_adapter")

# Load .env so OLLAMA_* vars are available when running this adapter directly.
load_dotenv()
logger.info("[Ollama Adapter] Loaded environment variables from .env")


def log_ollama_info() -> None:
    model = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
    logger.info(f"[Ollama Adapter] Config - OLLAMA_MODEL={model}, OLLAMA_URL={url}")

    try:
        result = subprocess.run(
            ["ollama", "--version"],
            capture_output=True,
            text=True,
            check=False,
        )
        version = (result.stdout or result.stderr).strip()
        if version:
            logger.info(f"[Ollama Adapter] ollama --version -> {version}")
        else:
            logger.warning("[Ollama Adapter] ollama --version returned empty output")
    except Exception as e:
        logger.error(f"[Ollama Adapter] Failed to run 'ollama --version': {e}")


log_ollama_info()


class ChatContext(BaseModel):
    menu_context: str | None = None
    conversation_history: list[Dict[str, Any]] | None = None


class ChatRequest(BaseModel):
    text: str
    prompt: str | None = None
    context: ChatContext | None = None


class ChatResponse(BaseModel):
    assistant_message: str


app = FastAPI(title="Local LLM Adapter", version="0.1.0")


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    system_content = req.prompt or "You are a helpful menu and diet assistant."
    user_content = req.text

    ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
    ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")

    # Limit how many tokens the model is allowed to generate so responses are faster.
    # You can override this with OLLAMA_NUM_PREDICT in .env, for example 256.
    try:
        num_predict = int(os.getenv("OLLAMA_NUM_PREDICT", "256"))
    except ValueError:
        num_predict = 256

    payload = {
        "model": ollama_model,
        "messages": [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
        "stream": False,
        "options": {
            "num_predict": num_predict,
        },
    }

    async with httpx.AsyncClient(timeout=90.0) as client:
        res = await client.post(ollama_url, json=payload)
        res.raise_for_status()
        data = res.json()

    # Ollama chat response shape: {"message": {"role": "...", "content": "..."}, ...}
    message = data.get("message", {}) if isinstance(data, dict) else {}
    content = message.get("content", "").strip()

    if not content:
        content = "Sorry, I could not generate a response right now."

    return ChatResponse(assistant_message=content)




