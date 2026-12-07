"""Web server: serves the demo site + chat widget, and a /api/chat endpoint.

Run:  .venv/bin/uvicorn server:app --reload
Open: http://localhost:8000
"""

from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

BASE = Path(__file__).parent
load_dotenv(BASE / ".env")

import anthropic  # noqa: E402  (import after .env is loaded)

from bot import WineryBot  # noqa: E402

app = FastAPI()
bot = WineryBot()

# One conversation history per browser session. In-memory is fine for a demo;
# for a real client you'd use Redis or a database, and expire old sessions.
sessions: dict[str, list] = {}


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=1000)


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    history = sessions.setdefault(req.session_id, [])
    if len(history) > 60:
        return {"reply": "This chat is getting long! Please refresh the page to start a new one."}
    try:
        return {"reply": bot.chat(history, req.message)}
    except anthropic.RateLimitError:
        raise HTTPException(429, "Busy right now, please try again in a moment.")
    except anthropic.APIStatusError as e:
        print(f"[api error] {e.status_code}: {e.message}")
        raise HTTPException(502, "The assistant is unavailable right now.")
    except anthropic.APIConnectionError:
        raise HTTPException(503, "Couldn't reach the assistant. Please try again.")


@app.get("/")
def home() -> FileResponse:
    return FileResponse(BASE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
