"""API Key authentication — bắt buộc header X-API-Key trùng AGENT_API_KEY."""
import secrets
from typing import Optional

from fastapi import HTTPException, Security
from fastapi.security.api_key import APIKeyHeader

from app.config import settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: Optional[str] = Security(api_key_header)) -> str:
    """Dependency kiểm tra X-API-Key; thiếu hoặc sai trả HTTP 401."""
    if not settings.agent_api_key or not api_key:
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    if not secrets.compare_digest(api_key, settings.agent_api_key):
        raise HTTPException(status_code=401, detail="Invalid API key")
    return api_key
