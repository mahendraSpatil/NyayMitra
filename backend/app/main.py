import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .llm.base import LLMProvider
from .llm.factory import get_llm
from .routers import auth
from .routers.v2 import case_events as v2_case_events
from .routers.v2 import cases as v2_cases
from .routers.v2 import chat as v2_chat
from .routers.v2 import document_fields as v2_document_fields
from .routers.v2 import documents as v2_documents
from .routers.v2 import hearings as v2_hearings
from .routers.v2 import invites as v2_invites
from .routers.v2 import tasks as v2_tasks
from .routers.v2 import ws as v2_ws
from .services.v2.connections import manager as ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    ws_manager.bind_loop(asyncio.get_running_loop())
    yield


app = FastAPI(title="NyayMitra AI Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_origin_regex=r"http://localhost:\d+" if settings.cors_allow_localhost_regex else None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)


_LLM_STATUS_MAX_AGE_S = 15.0
_LLM_STATUS_WAIT_S = 2.0
_llm_status: dict = {"provider": None, "ok": False, "at": 0.0}


async def _llm_is_up(llm: LLMProvider) -> bool:
    state = _llm_status
    if state["provider"] is llm and time.monotonic() - state["at"] < _LLM_STATUS_MAX_AGE_S:
        return state["ok"]
    try:
        ok = bool(await asyncio.wait_for(llm.health(), timeout=_LLM_STATUS_WAIT_S))
    except Exception:
        ok = False
    state.update(provider=llm, ok=ok, at=time.monotonic())
    return ok


@app.get("/health", tags=["health"])
async def health(llm: LLMProvider = Depends(get_llm)) -> dict:
    return {
        "status": "ok",
        "llm": await _llm_is_up(llm),
        "llmProvider": llm.name,
        "llmModel": settings.llm_model_name,
        "llmPromptFormat": settings.llm_prompt_format,
    }


app.include_router(auth.router, prefix="/api/v2")
app.include_router(v2_cases.router, prefix="/api/v2")
app.include_router(v2_hearings.router, prefix="/api/v2")
app.include_router(v2_case_events.router, prefix="/api/v2")
app.include_router(v2_documents.router, prefix="/api/v2")
app.include_router(v2_document_fields.router, prefix="/api/v2")
app.include_router(v2_chat.router, prefix="/api/v2")
app.include_router(v2_invites.router, prefix="/api/v2")
app.include_router(v2_tasks.router, prefix="/api/v2")
app.include_router(v2_ws.router, prefix="/api/v2")
