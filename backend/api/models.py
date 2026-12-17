"""模型型錄 API：查詢內建免費供應商與模型清單，支援篩選。"""
from typing import Optional

from fastapi import APIRouter

import storage

router = APIRouter()


@router.get("")
async def list_models(
    type: Optional[str] = None,      # 模型類型篩選：chat/reasoning/embedding/vision
    provider: Optional[str] = None,  # 供應商 id 篩選
    q: Optional[str] = None,         # 名稱模糊搜尋
) -> dict:
    """回傳模型型錄（攤平所有供應商的模型，附屬供應商資訊）。"""
    catalog = await storage.get_catalog()
    keys = await storage.get_keys()

    items = []
    for p in catalog:
        if provider and p["id"] != provider:
            continue
        for m in p.get("models", []):
            if type and m.get("type") != type:
                continue
            if q and q.lower() not in m.get("name", "").lower() and q.lower() not in m.get("id", "").lower():
                continue
            items.append({
                **m,
                "provider_id": p["id"],
                "provider_name": p["name"],
                "has_key": bool(keys.get(p["id"])) or bool(p.get("key_env") is None or not p.get("key_env")),
            })

    return {"count": len(items), "items": items}
