import logging
from contextlib import asynccontextmanager

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.health import router as health_router
from api.routes.ask import router as ask_router
from api.routes.events import router as events_router
from api.routes.ingest import router as ingest_router
from storage.qdrant_client import get_qdrant
from storage.postgres_client import get_postgres

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    qdrant = get_qdrant()
    qdrant.ensure_collection()
    
    pg = get_postgres()
    pg.init_tables()
    pg.seed_scope_registry()
    pg.seed_demo_users()
    
    logger.info("Preloading cross-encoder reranker model...")
    from retrieval.reranker import preload_reranker
    preload_reranker()
    
    logger.info("Aletheia started — Qdrant collection ready, Postgres seeded, Reranker loaded")
    yield
    logger.info("Aletheia shutting down")


app = FastAPI(
    title="Aletheia",
    description="Company knowledge assistant",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(health_router)
app.include_router(ask_router)
app.include_router(events_router)
app.include_router(ingest_router)


@app.get("/")
async def root():
    return {"name": "Aletheia", "status": "running", "version": "0.1.0"}
