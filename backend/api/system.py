"""系統 API：健康檢查、設定讀寫（failover 順序）、自我重啟。"""
import asyncio
import os
import subprocess
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

import storage

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    """健康檢查。"""
    return {"status": "ok", "service": "ONLINE_AI", "version": "1.0.0"}


class SettingsPayload(BaseModel):
    """設定更新请求體（failover 順序、服務埠）。"""
    failover_order: Optional[list[str]] = None
    server_port: Optional[int] = None


@router.get("/settings")
async def get_settings() -> dict:
    """取得使用者設定。"""
    return await storage.get_settings()


@router.put("/settings")
async def update_settings(payload: SettingsPayload) -> dict:
    """更新使用者設定（仅允许更新 failover_order 與 server_port）。"""
    settings = await storage.get_settings()
    if payload.failover_order is not None:
        settings["failover_order"] = payload.failover_order
    if payload.server_port is not None:
        if not (1 <= payload.server_port <= 65535):
            raise HTTPException(status_code=400, detail="server_port 必須介於 1–65535")
        settings["server_port"] = payload.server_port
    await storage.save_settings(settings)
    return settings


@router.post("/restart")
async def restart_service(background_tasks: BackgroundTasks) -> dict:
    """自我重啟：丟一個 detached PowerShell 等本程式結束後重跑 start.ps1。

    start.ps1 會讀取 data/settings.json 最新的 server_port，
    因此「先存埠號、再按重新啟動」即可換埠生效。
    """
    root = Path(__file__).resolve().parent.parent.parent
    pid = os.getpid()
    helper = (
        # 等舊程序結束（本程式約 1 秒後退出），再啟動新實例
        f"while (Get-Process -Id {pid} -ErrorAction SilentlyContinue) "
        "{ Start-Sleep -Milliseconds 300 }; "
        "Start-Sleep -Seconds 1; "
        f"& '{root}\\start.ps1'"
    )
    log_path = root / ".tmp" / "restart.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with open(log_path, "w", encoding="utf-8") as log:
        subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", helper],
            cwd=str(root),
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

    async def _exit_after_response() -> None:
        # 回覆送出後 1 秒退出，讓 helper 接手啟動新實例
        await asyncio.sleep(1.0)
        os._exit(0)

    background_tasks.add_task(_exit_after_response)
    return {"ok": True, "message": "正在重新啟動"}
