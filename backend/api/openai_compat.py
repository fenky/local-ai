"""OpenAI 相容 API：讓 IDE 與外掛工具（Cline、Continue、Cursor、自訂腳本等）
直接以 http://127.0.0.1:8700/v1 作為 base URL 接入。

模型命名慣例：`{provider_id}/{model_id}`，例如
`blockrun/nvidia/nemotron-3-super-120b`。
特殊模型 `auto`：依 failover 順序自動選一家可用供應商。
"""
import json
import os

import httpx
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

import storage

router = APIRouter()


def _split_model(model: str) -> tuple:
    """拆解 model 字串為 (provider_id, model_id)。"""
    if model == "auto" or "/" not in model:
        return None, model
    pid, _, mid = model.partition("/")
    return pid, mid


def _headers_for(key: str) -> dict:
    return {"Authorization": f"Bearer {key}"} if key else {}


def _resolve_url(provider: dict) -> str:
    return provider["base_url"].replace(
        "{ACCOUNT_ID}", os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
    )


@router.get("/models")
async def list_models() -> dict:
    """列出所有可用模型（OpenAI /v1/models 格式）。"""
    catalog = await storage.get_catalog()
    data = [
        {
            "id": "auto",
            "object": "model",
            "owned_by": "online_ai",
            "description": "依 failover 順序自動選擇可用供應商",
        }
    ]
    for p in catalog:
        for m in p.get("models", []):
            data.append(
                {
                    "id": f"{p['id']}/{m['id']}",
                    "object": "model",
                    "owned_by": p["id"],
                    "description": f"{m.get('name', m['id'])} @ {p['name']}",
                }
            )
    return {"object": "list", "data": data}


async def _resolve(model: str) -> tuple:
    """解析 model 字串，回傳 (provider, key, model_id)。"""
    pid, mid = _split_model(model)
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()

    if pid is None:
        # auto：依 failover 順序找第一家有 key（或免 key）的供應商
        settings = await storage.get_settings()
        order = settings.get("failover_order") or []
        ordered = {p["id"]: p for p in catalog}
        candidates = [ordered.pop(x) for x in order if x in ordered]
        candidates += list(ordered.values())
        for p in candidates:
            key = keys.get(p["id"], "")
            env_name = p.get("key_env") or ""
            if not key and env_name:
                key = os.environ.get(env_name, "")
            if key or not env_name:
                models = p.get("models", [])
                return p, key, (models[0]["id"] if models else "")
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="沒有可用的供應商")

    provider = next((p for p in catalog if p["id"] == pid), None)
    if provider is None:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=404,
            detail=f"未知的供應商 '{pid}'，可用：auto 或 {pid}/<model>",
        )
    key = keys.get(pid, "")
    env_name = provider.get("key_env") or ""
    if not key and env_name:
        key = os.environ.get(env_name, "")
    return provider, key, mid


def _upstream_body(payload: dict, model_id: str) -> dict:
    """組出上游 OpenAI 相容请求 body（僅轉送標準欄位）。"""
    body: dict = {"model": model_id, "messages": payload.get("messages", [])}
    for field in ("temperature", "max_tokens", "top_p", "stop", "stream"):
        if field in payload:
            body[field] = payload[field]
    return body


@router.post("/chat/completions")
async def chat_completions(payload: dict):
    """OpenAI 相容聊天入口（串流與非串流）。"""
    from fastapi import HTTPException

    model = payload.get("model") or "auto"
    stream = bool(payload.get("stream"))
    provider, key, model_id = await _resolve(model)
    if not model_id:
        raise HTTPException(status_code=400, detail="此供應商沒有模型")

    body = _upstream_body(payload, model_id)
    url = f"{_resolve_url(provider)}/chat/completions"
    headers = _headers_for(key)

    # --- 非串流 ---
    if not stream:
        async with httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=15.0)) as client:
            resp = await client.post(url, headers=headers, json=body)
            if resp.status_code != 200:
                raise HTTPException(status_code=resp.status_code, detail=resp.text[:500])
            data = resp.json()
            data["model"] = model  # 回傳使用者要求的模型名，保持一致
            return data

    # --- 串流：轉發上游 SSE；auto 模式遇錯自動換家 ---
    async def sse_stream():
        nonlocal provider, key, model_id, url, headers
        tried: list[str] = []
        client = httpx.AsyncClient(timeout=httpx.Timeout(180.0, connect=15.0))
        try:
            while True:
                body["stream"] = True
                async with client.stream("POST", url, headers=headers, json=body) as resp:
                    if resp.status_code != 200:
                        err = (await resp.aread()).decode(errors="replace")[:300]
                        tried.append(f"{provider['id']}: {resp.status_code}")
                        if provider["id"] == _split_model(model)[0] and _split_model(model)[0]:
                            # 指定供應商：不跨家
                            yield _err_event(err)
                            return
                        nxt = await _next_available(keys=await storage.get_keys(), tried=tried)
                        if nxt is None:
                            yield _err_event("所有供應商都失敗")
                            return
                        provider, key, model_id, url = nxt
                        headers = _headers_for(key)
                        body["model"] = model_id
                        continue
                    async for line in resp.aiter_lines():
                        if line.strip():
                            yield f"{line}\n\n"
                    return
        except httpx.HTTPError as exc:
            tried.append(f"{provider['id']}: {exc}")
            nxt = await _next_available(keys=await storage.get_keys(), tried=tried)
            if nxt is None:
                yield _err_event(str(exc))
                return
            provider, key, model_id, url = nxt
            headers = _headers_for(key)
            body["model"] = model_id
        finally:
            await client.aclose()

    return StreamingResponse(sse_stream(), media_type="text/event-stream")


async def _next_available(keys: dict, tried: list) -> tuple:
    """auto 模式：取下一家未嘗試過、有 key（或免 key）的供應商。"""
    catalog = await storage.get_catalog()
    settings = await storage.get_settings()
    order = settings.get("failover_order") or []
    ordered = {p["id"]: p for p in catalog}
    candidates = [ordered.pop(x) for x in order if x in ordered]
    candidates += list(ordered.values())
    for p in candidates:
        if any(t.startswith(f"{p['id']}:") for t in tried):
            continue
        key = keys.get(p["id"], "")
        env_name = p.get("key_env") or ""
        if not key and env_name:
            key = os.environ.get(env_name, "")
        if key or not env_name:
            models = p.get("models", [])
            return p, key, (models[0]["id"] if models else ""), f"{_resolve_url(p)}/chat/completions"
    return None


def _err_event(msg: str) -> str:
    """串流中的錯誤事件（OpenAI 相容格式）。"""
    return f"data: {json.dumps({'error': msg}, ensure_ascii=False)}\n\n"
