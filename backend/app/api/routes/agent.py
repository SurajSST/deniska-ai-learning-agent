from fastapi import APIRouter, Depends
from backend.app.admin.auth import require_admin_session
from backend.app.agent.orchestrator import LearningAgent
from backend.app.core.schemas import ChatRequest, ChatResponse
router = APIRouter(tags=["agent"])
agent = LearningAgent()
@router.post("/agent/chat", response_model=ChatResponse, dependencies=[Depends(require_admin_session)])
async def chat(request: ChatRequest) -> ChatResponse:
    return await agent.respond(request)
