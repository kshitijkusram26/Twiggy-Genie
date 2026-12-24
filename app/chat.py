import json

from fastapi import APIRouter, Depends, Request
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
            yield 'data: {"type": "reply", "text": "Something went wrong. Please try again."}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream")
