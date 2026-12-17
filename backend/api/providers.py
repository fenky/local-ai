"""供應商管理 API：型錄列表、key 設定與遮罩顯示、连通性測試。"""
import os
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

import storage

router = APIRouter()


class KeyPayload(BaseModel):
    """key 設定请求體。"""
    key: str


class KeyResponse(BaseModel):
    """key 狀態回傳（遮罩，不回傳明文）。"""
    provider_id: str
    has_key: bool
    masked_key: str
    source: str  # config（本地 key 檔）或 env（環境變數）


def _resolve_key(provider: dict, keys: dict) -> tuple[str, str]:
    """解析供應商可用的 key：本地 key 檔優先，其次環境變數。回傳 (key, source)。"""
    pid = provider["id"]
    if keys.get(pid):
        return keys[pid], "config"
    env_name = provider.get("key_env") or ""
    if env_name and os.environ.get(env_name):
        return os.environ[env_name], "env"
    return "", ""


def _list_rank(p: dict, has_key: bool) -> int:
    """供應商列表排序優先序（數值越小越前面）。

    0：完全免 key 即可使用（signup == "none"，如 BlockRun）
    1：免 key（key_env 為空，可匿名使用，如 Kilo）
    2：已設定 key
    3：未設定 key
    """
    if p.get("signup") == "none":
        return 0
    if not p.get("key_env"):
        return 1
    if has_key:
        return 2
    return 3


@router.get("")
async def list_providers() -> list[dict]:
    """列出所有免費供應商（含 key 狀態、模型清單），ready 者排前面。"""
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()
    result = []
    for p in catalog:
        key, source = _resolve_key(p, keys)
        result.append({
            **p,
            "has_key": bool(key),
            "masked_key": storage.mask_key(key),
            "key_source": source,
        })
    # 穩定排序：同優先序內維持型錄原有順序
    result.sort(key=lambda r: _list_rank(r, r["has_key"]))
    return result


@router.get("/{provider_id}")
async def get_provider(provider_id: str) -> dict:
    """取得單一供應商詳細資料。"""
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()
    for p in catalog:
        if p["id"] == provider_id:
            key, source = _resolve_key(p, keys)
            return {
                **p,
                "has_key": bool(key),
                "masked_key": storage.mask_key(key),
                "key_source": source,
            }
    raise HTTPException(status_code=404, detail="找不到此供應商")


@router.put("/{provider_id}/key")
async def update_key(provider_id: str, payload: KeyPayload) -> KeyResponse:
    """設定或清除某供應商的 API key（空字串＝清除）。"""
    catalog = await storage.get_catalog()
    if not any(p["id"] == provider_id for p in catalog):
        raise HTTPException(status_code=404, detail="找不到此供應商")
    await storage.set_key(provider_id, payload.key.strip())
    keys = await storage.get_keys()
    key = keys.get(provider_id, "")
    return KeyResponse(
        provider_id=provider_id,
        has_key=bool(key),
        masked_key=storage.mask_key(key),
        source="config" if key else "",
    )


@router.post("/{provider_id}/test")
async def test_provider(provider_id: str) -> dict:
    """測試供應商连通性：發一個最小的 chat completion 请求。"""
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()
    provider = next((p for p in catalog if p["id"] == provider_id), None)
    if provider is None:
        raise HTTPException(status_code=404, detail="找不到此供應商")

    key, _ = _resolve_key(provider, keys)
    # 無 key 時仍嘗試連線：部分供應商（如 Kilo AI Gateway）允許匿名使用；
    # 若該家需要 key，會由上游回應 401 並顯示錯誤訊息

    base_url = provider["base_url"].replace("{ACCOUNT_ID}", os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""))
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    models = provider.get("models", [])
    test_model = models[0]["id"] if models else "gpt-4o-mini"

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json={
                    "model": test_model,
                    "messages": [{"role": "user", "content": "ping"}],
                    "max_tokens": 1,
                },
            )
        ok = resp.status_code == 200
        message = "connected" if ok else resp.text[:200]
        return {"ok": ok, "status": resp.status_code, "message": message}
    except httpx.HTTPError as exc:
        return {"ok": False, "status": 0, "message": f"連線失敗：{exc}"}
