from typing import Any
import os

from fastapi import APIRouter, Depends, Query

from api.auth import require_auth
from api.generation import generate_answer
from storage.qdrant_client import get_qdrant
from storage.neo4j_client import get_neo4j
from storage.postgres_client import get_postgres
from retrieval.rbac import get_permitted_scopes
from retrieval.pipeline import run_retrieval_pipeline


router = APIRouter(prefix="/ask", tags=["retrieval"])

DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() in ("true", "1", "yes")


@router.post("")
async def ask(
    query: str,
    top_k: int = 10,
    conversation_id: int | None = Query(default=None, description="Conversation ID for multi-turn chat"),
    user_id: str = Depends(require_auth),
) -> dict[str, Any]:
    qdrant = get_qdrant()
    neo4j = get_neo4j()
    pg = get_postgres()
    
    permitted_scopes = get_permitted_scopes(user_id)
    
    conversation_history = None
    if conversation_id is not None:
        conversation_history = pg.get_conversation_messages(conversation_id)
    
    result = run_retrieval_pipeline(
        query=query,
        permitted_scopes=permitted_scopes,
        qdrant_client=qdrant,
        neo4j_client=neo4j,
        top_k=top_k,
        demo_mode=DEMO_MODE,
    )
    
    sources = result.sources
    
    answer = generate_answer(
        query,
        sources,
        conversation_history=conversation_history,
        demo_mode=DEMO_MODE,
    )
    
    if conversation_id is None:
        new_conv = pg.create_conversation(user_id)
        conversation_id = new_conv
    
    pg.add_message(conversation_id, "user", query)
    pg.add_message(conversation_id, "assistant", answer)
    
    return {
        "query": query,
        "answer": answer,
        "sources": sources,
        "total": len(sources),
        "user_id": user_id,
        "conversation_id": conversation_id,
        "route": result.route,
        "entities": result.entities[:5] if result.entities else [],
        "timeline": result.timeline,
    }
