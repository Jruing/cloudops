"""FastAPI 应用入口：路由注册、CORS、启动初始化。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.db.init_db import init_db, seed_data
from app.db.session import SessionLocal


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_data(db)
    finally:
        db.close()
    yield


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 开发环境放开；生产由 nginx 同源代理
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from app.api import auth, clouds, roles, servers, services, sftp, stats, users, webshell  # noqa: E402

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(servers.router)
app.include_router(services.router)
app.include_router(clouds.router)
app.include_router(stats.router)
app.include_router(webshell.router)
app.include_router(sftp.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}
