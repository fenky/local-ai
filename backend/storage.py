"""儲存層：管理供應商 key 與自訂設定（本地 JSON 檔，非同步 I/O）。"""
import asyncio
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CATALOG_PATH = DATA_DIR / "free_providers.json"   # 內建供應商型錄
KEYS_PATH = DATA_DIR / "keys.json"                 # 各供應商 API key（不進版控）
SETTINGS_PATH = DATA_DIR / "settings.json"         # 使用者設定（failover 順序等）


async def _read_json(path: Path, default: Any) -> Any:
    """非同步讀取 JSON 檔，檔不存在時回傳預設值。"""
    def _load() -> Any:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    return await asyncio.to_thread(_load)


async def _write_json(path: Path, data: Any) -> None:
    """非同步寫入 JSON 檔。"""
    def _save() -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    await asyncio.to_thread(_save)


async def init_storage() -> None:
    """確保必要的儲存檔存在。"""
    if not KEYS_PATH.exists():
        await _write_json(KEYS_PATH, {})
    if not SETTINGS_PATH.exists():
        await _write_json(SETTINGS_PATH, {"failover_order": []})


async def get_catalog() -> list[dict]:
    """取得內建免費供應商型錄。"""
    data = await _read_json(CATALOG_PATH, {"providers": []})
    return data.get("providers", [])


async def get_keys() -> dict[str, str]:
    """取得所有已儲存的 API key（{provider_id: key}）。"""
    return await _read_json(KEYS_PATH, {})


async def set_key(provider_id: str, key: str) -> None:
    """儲存單一供應商的 API key。"""
    keys = await get_keys()
    if key:
        keys[provider_id] = key
    else:
        keys.pop(provider_id, None)
    await _write_json(KEYS_PATH, keys)


async def get_settings() -> dict:
    """取得使用者設定。"""
    return await _read_json(SETTINGS_PATH, {"failover_order": []})


async def save_settings(settings: dict) -> None:
    """覆蓋儲存使用者設定。"""
    await _write_json(SETTINGS_PATH, settings)


def mask_key(key: str) -> str:
    """key 遮罩：只顯示前 4 與後 4 字元。"""
    if not key:
        return ""
    if len(key) <= 8:
        return key[:2] + "****"
    return key[:4] + "****" + key[-4:]
