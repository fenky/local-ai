"""ONLINE_AI 程式進入點：建立 FastAPI 應用並掛載總路由與前端靜態檔。"""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from router import api_router
from storage import init_storage

# 專案根目錄與前端建置產物路徑
ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 啟動時初始化儲存（key 檔、設定檔）
    await init_storage()
    yield


app = FastAPI(title="ONLINE_AI", version="1.0.0", lifespan=lifespan)

# 開發模式允許前端 dev server 跨來源存取
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 掛載總路由（集中管理所有 API 模組）
app.include_router(api_router, prefix="/api")

# OpenAI 相容端點（供 IDE／外掛工具接入）：http://127.0.0.1:8700/v1
from api import openai_compat

app.include_router(openai_compat.router, prefix="/v1")


# 若前端已建置，提供靜態檔與 SPA fallback（production 模式）
# 注意：此路由註冊在 /api 總路由之後，故 /api/* 仍優先进入 API
if FRONTEND_DIST.exists():
    from fastapi.responses import FileResponse

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        # 實際存在的檔案（js/css/圖示）直接服務；其余路徑回 index.html 交給前端路由
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and candidate.is_relative_to(FRONTEND_DIST.resolve()):
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8700)
