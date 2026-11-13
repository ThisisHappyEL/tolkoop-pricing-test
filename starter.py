"""Учебный фрагмент для тестового задания ТОЛЬКООПТ.
Python 3.10+, только стандартная библиотека.
Запуск примера: python starter.py
Запуск тестов:  python -m unittest starter.py
"""

import asyncio
from decimal import Decimal, ROUND_FLOOR
from typing import Any, Callable, Coroutine, Dict, List, Optional

# Константы бизнес-логики
OUR_SHOP_NAME = "MYSHOP"
MAX_DELIVERY_DAYS = 6
DISCOUNT_RATE = Decimal("0.015")        # 1.5%
ONE_MINUS_DISCOUNT = Decimal("0.985")   # 100% - 1.5%
MAX_ALLOWED_DEVIATION = Decimal("0.30") # 30%
PENNY = Decimal("0.01")


async def recommend_price(
    fetch_offers: Callable[[], Coroutine[Any, Any, Dict[str, Any]]],
    current_price: Decimal,
    min_price: Decimal,
    timeout_s: float = 2.0,
) -> Dict[str, Any]:
    """
    Рассчитывает рекомендованную цену на основе предложений конкурентов.
    """
    # 1. Ограничение ожидания fetch_offers и обработка ошибок источника
    try:
        result = await asyncio.wait_for(fetch_offers(), timeout=timeout_s)
    except asyncio.TimeoutError:
        return {
            "price": current_price,
            "decision": "HOLD",
            "reason": "Таймаут ожидания ответа от источника данных",
        }
    except Exception as e:
        return {
            "price": current_price,
            "decision": "HOLD",
            "reason": f"Ошибка источника данных: {type(e).__name__}",
        }

    if not isinstance(result, dict) or result.get("status") != "success":
        return {
            "price": current_price,
            "decision": "HOLD",
            "reason": f"Некорректный статус источника: {result.get('status') if isinstance(result, dict) else 'unknown'}",
        }

    raw_offers: List[Dict[str, Any]] = result.get("offers", [])

    # 2 и 3. Фильтрация: доставка <= 6 дней и исключение собственного магазина
    suitable_prices: List[Decimal] = []
    for offer in raw_offers:
        seller = str(offer.get("seller", "")).strip().upper()
        if seller == OUR_SHOP_NAME:
            continue

        delivery_days: Optional[int] = offer.get("delivery_days")
        if delivery_days is not None and delivery_days <= MAX_DELIVERY_DAYS:
            price = offer.get("price")
            if isinstance(price, Decimal):
                suitable_prices.append(price)

    # 4. Если подходящих предложений нет -> HOLD с текущей ценой
    if not suitable_prices:
        return {
            "price": current_price,
            "decision": "HOLD",
            "reason": "Нет подходящих предложений конкурентов с доставкой <= 6 дней",
        }

    # 5. Расчет: мин. цена конкурента - 1.5%, округление вниз (ROUND_FLOOR) до копейки
    min_comp_price = min(suitable_prices)
    discounted = min_comp_price * ONE_MINUS_DISCOUNT
    calculated_price = discounted.quantize(PENNY, rounding=ROUND_FLOOR)

    # Рекомендация — максимум из расчетной цены и min_price
    recommendation = max(calculated_price, min_price)

    # 6. Проверка отклонения от текущей цены более чем на 30%
    # Отклонение: |recommendation - current_price| / current_price
    price_diff = abs(recommendation - current_price)
    deviation = price_diff / current_price

    if deviation > MAX_ALLOWED_DEVIATION:
        decision = "REVIEW"
        reason = f"Отклонение от текущей цены ({deviation * 100:.2f}%) превышает 30%"
    else:
        decision = "APPLY"
        reason = "Цена рассчитана успешно в пределах допустимого отклонения"

    return {
        "price": recommendation,
        "decision": decision,
        "reason": reason,
    }


async def sample_fetch_offers() -> Dict[str, Any]:
    return {
        "status": "success",
        "offers": [
            {"seller": "myshop", "price": Decimal("4300.00"), "delivery_days": 2},
            {"seller": "PARTS", "price": Decimal("4800.00"), "delivery_days": 3},
            {"seller": "SLOW", "price": Decimal("4700.00"), "delivery_days": 8},
        ],
    }


if __name__ == "__main__":
    res = asyncio.run(
        recommend_price(
            sample_fetch_offers,
            current_price=Decimal("4900.00"),
            min_price=Decimal("4500.00"),
        )
    )
    print("Результат запуска sample_fetch_offers:")
    print(res)