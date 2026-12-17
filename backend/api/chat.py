"""Chat 中轉 API：統一聊天入口，支援 SSE 串流與 failover 自動容錯。"""
import json
import os
from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import storage

router = APIRouter()


class ChatMessage(BaseModel):
    """單則對話訊息。"""
    role: str
    content: str


class ChatRequest(BaseModel):
    """聊天请求體。"""
    provider_id: Optional[str] = None   # 指定供應商；不指定時依 failover 順序
    model: Optional[str] = None         # 指定模型；不指定時用該供應商第一個模型
    messages: list[ChatMessage]
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    failover: bool = True               # 遇錯自動換下一家
    stream: bool = True


async def _resolve_provider(provider_id: Optional[str]) -> tuple[dict, str]:
    """解析要使用的供應商，回傳 (provider, key)。"""
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()

    if provider_id:
        provider = next((p for p in catalog if p["id"] == provider_id), None)
        if provider is None:
            raise HTTPException(status_code=404, detail="找不到此供應商")
        candidates = [provider]
    else:
        # 依 failover 設定順序排列；無設定则用型錄順序
        settings = await storage.get_settings()
        order = settings.get("failover_order") or []
        ordered = {p["id"]: p for p in catalog}
        candidates = [ordered.pop(pid) for pid in order if pid in ordered]
        candidates += list(ordered.values())

    for p in candidates:
        key = keys.get(p["id"], "")
        env_name = p.get("key_env") or ""
        if not key and env_name:
            key = os.environ.get(env_name, "")
        if key or not env_name:
            # 有 key，或該供應商免 key（如 BlockRun）
            return p, key

    raise HTTPException(status_code=400, detail="沒有任何已設定 key 的供應商")


def _build_body(payload: ChatRequest, provider: dict) -> dict:
    """組出 OpenAI 相容的请求 body。"""
    models = provider.get("models", [])
    model = payload.model or (models[0]["id"] if models else "")
    body: dict = {
        "model": model,
        "messages": [m.model_dump() for m in payload.messages],
        "stream": payload.stream,
    }
    if payload.temperature is not None:
        body["temperature"] = payload.temperature
    if payload.max_tokens is not None:
        body["max_tokens"] = payload.max_tokens
    return body


def _resolve_url(provider: dict) -> str:
    """解析 base_url（取代模板變數）。"""
    return provider["base_url"].replace(
        "{ACCOUNT_ID}", os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    )


@router.post("")
async def chat(payload: ChatRequest):
    """统一聊天入口。stream=True 時回傳 SSE 串流；否则回傳完整 JSON。"""
    provider, key = await _resolve_provider(payload.provider_id)
    body = _build_body(payload, provider)
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    url = f"{_resolve_url(provider)}/chat/completions"

    tried: list[str] = []  # 已嘗試失敗的供應商（failover 用）

    async def stream_with_failover():
        # headers 在 failover 換家時會重新指定，必須一併宣告為 nonlocal，
        # 否則 Python 視為區域變數，第一次迴圈讀取即 UnboundLocalError
        nonlocal provider, key, url, headers
        client = httpx.AsyncClient(timeout=httpx.Timeout(120.0, connect=15.0))
        try:
            while True:
                body["stream"] = True
                async with client.stream(
                    "POST", url, headers=headers, json=body
                ) as resp:
                    # 非 200：记录失败，若啟用 failover 则换下一家
                    if resp.status_code != 200:
                        error_text = (await resp.aread()).decode(errors="replace")[:300]
                        tried.append(f"{provider['id']} (HTTP {resp.status_code}: {error_text})")
                        if not payload.failover:
                            yield _sse({"error": error_text, "provider": provider["id"]})
                            return
                        nxt = await _next_candidate(payload, tried)
                        if nxt is None:
                            yield _sse({"error": "所有供應商都失败", "tried": tried})
                            return
                        provider, key, url = nxt
                        headers = {"Authorization": f"Bearer {key}"} if key else {}
                        continue

                    # 串流中轉：逐行讀取上游 SSE 並轉發
                    async for line in resp.aiter_lines():
                        if line.strip():
                            yield f"{line}\n\n"
                    return
        except httpx.HTTPError as exc:
            tried.append(f"{provider['id']} (連線失敗: {exc})")
            if not payload.failover:
                yield _sse({"error": str(exc)})
                return
            nxt = await _next_candidate(payload, tried)
            if nxt is None:
                yield _sse({"error": "所有供應商都失败", "tried": tried})
                return
            provider, key, url = nxt
            headers = {"Authorization": f"Bearer {key}"} if key else {}
        finally:
            await client.aclose()

    async def plain_response():
        """非串流模式：直接呼叫並回傳完整结果。"""
        body["stream"] = False
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=resp.text[:500])
            data = resp.json()
            data["_provider"] = provider["id"]
            return data

    if not payload.stream:
        return await plain_response()

    return StreamingResponse(stream_with_failover(), media_type="text/event-stream")


async def _next_candidate(payload: ChatRequest, tried: list[str]):
    """failover：取下一個未嘗試過的供應商，回傳 (provider, key, url) 或 None。"""
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()
    settings = await storage.get_settings()
    order = settings.get("failover_order") or []

    ordered = {p["id"]: p for p in catalog}
    candidates = [ordered.pop(pid) for pid in order if pid in ordered]
    candidates += list(ordered.values())

    for p in candidates:
        if any(t.startswith(f"{p['id']} ") for t in tried):
            continue
        if payload.provider_id and p["id"] != payload.provider_id:
            continue  # 指定供應商時不跨家
        key = keys.get(p["id"], "")
        env_name = p.get("key_env") or ""
        if not key and env_name:
            key = os.environ.get(env_name, "")
        if key or not env_name:
            return p, key, f"{_resolve_url(p)}/chat/completions"
    return None


def _sse(data: dict) -> str:
    """把 dict 包成 SSE data 行。"""
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
