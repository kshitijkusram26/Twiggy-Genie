import json
import os

import httpx

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.agent import run_turn
from app.auth import bearer, current_user_id

router = APIRouter()


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=500)


@router.post("/api/chat")
def chat(body: Message, request: Request, user_id: int = Depends(current_user_id),
         credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    async def events():
        try:
            async for event in run_turn(request.app, credentials.credentials, user_id, body.message):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as error:
            print("chat failed:", repr(error))
            text = "Something went wrong. Please try again."
            if "429" in str(error):
                text = "Something went wrong: the AI rate limit is reached. Please try again later."
            yield f"data: {json.dumps({'type': 'reply', 'text': text})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.post("/api/transcribe")
async def transcribe(request: Request, user_id: int = Depends(current_user_id)):
    """Speech to text with Groq Whisper. The body is the recorded audio."""
    audio = await request.body()
    if not 0 < len(audio) <= 2_000_000:
        raise HTTPException(413, "recording is empty or too long")
    kind = request.headers.get("content-type", "audio/webm").split(";")[0]
    async with httpx.AsyncClient(timeout=30) as http:
        r = await http.post("https://api.groq.com/openai/v1/audio/transcriptions",
                            headers={"Authorization": f"Bearer {os.getenv('LLM_API_KEY')}"},
                            files={"file": ("speech." + kind.split("/")[-1], audio, kind)},
                            data={"model": "whisper-large-v3-turbo", "language": "en",
                                  "prompt": "A food order in English or Hinglish, in Roman letters."})
    if r.status_code != 200:
        print("transcribe failed:", r.status_code, r.text[:200])
        raise HTTPException(502, "could not transcribe, please try again")
    return {"text": r.json()["text"]}
