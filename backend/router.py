"""總路由檔：集中 import 各功能 API 模組（單一職責，各模組獨立成檔案）。"""
from fastapi import APIRouter

from api import providers, models, chat, system

api_router = APIRouter()

# 各功能模組路由（prefix 依模組職責命名）
api_router.include_router(providers.router, prefix="/providers", tags=["providers"])
api_router.include_router(models.router, prefix="/models", tags=["models"])
api_router.include_router(chat.router, prefix="/chat", tags=["chat"])
api_router.include_router(system.router, prefix="/system", tags=["system"])
