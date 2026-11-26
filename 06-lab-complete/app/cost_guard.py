"""Cost guard — theo dõi và giới hạn ngân sách LLM trong Redis."""
import time

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _daily_key() -> str:
    return f"cost:daily:{time.strftime('%Y-%m-%d')}"


def _monthly_key() -> str:
    return f"cost:monthly:{time.strftime('%Y-%m')}"


def check_budget() -> None:
    """Gọi trước khi gọi LLM. Vượt DAILY_BUDGET_USD hoặc MONTHLY_BUDGET_USD → 402."""
    daily_used = float(r.get(_daily_key()) or 0.0)
    if daily_used >= settings.daily_budget_usd:
        raise HTTPException(status_code=402, detail="Daily budget exceeded")

    monthly_used = float(r.get(_monthly_key()) or 0.0)
    if monthly_used >= settings.monthly_budget_usd:
        raise HTTPException(status_code=402, detail="Monthly budget exceeded")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Cộng chi phí request vào Redis và trả về chi phí (USD)."""
    cost = (input_tokens / 1000.0) * PRICE_INPUT_PER_1K + (
        output_tokens / 1000.0
    ) * PRICE_OUTPUT_PER_1K

    dkey = _daily_key()
    mkey = _monthly_key()
    pipe = r.pipeline()
    pipe.incrbyfloat(dkey, cost)
    pipe.expire(dkey, 48 * 3600)
    pipe.incrbyfloat(mkey, cost)
    pipe.expire(mkey, 32 * 24 * 3600)
    pipe.execute()
    return cost
