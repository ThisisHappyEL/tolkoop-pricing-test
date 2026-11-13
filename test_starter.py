import asyncio
import unittest
from decimal import Decimal
from starter import recommend_price


class TestRecommendPrice(unittest.TestCase):

    def test_standard_calculation_apply(self):
        """1. Обычный успешный расчёт (базовый сценарий из ТЗ)."""
        async def mock_offers():
            return {
                "status": "success",
                "offers": [
                    # Должен быть исключен (наш магазин)
                    {"seller": "MyShop", "price": Decimal("4300.00"), "delivery_days": 2},
                    # Подходящий конкурент: 4800 * 0.985 = 4728.00
                    {"seller": "PARTS", "price": Decimal("4800.00"), "delivery_days": 3},
                    # Должен быть исключен (доставка > 6 дней)
                    {"seller": "SLOW", "price": Decimal("4700.00"), "delivery_days": 8},
                ],
            }

        result = asyncio.run(
            recommend_price(
                mock_offers,
                current_price=Decimal("4900.00"),
                min_price=Decimal("4500.00"),
            )
        )

        self.assertEqual(result["price"], Decimal("4728.00"))
        self.assertEqual(result["decision"], "APPLY")
        self.assertIn("успешно", result["reason"])

    def test_timeout_fallback_to_hold(self):
        """2. Сбой источника: таймаут ожидания -> возвращает текущую цену и HOLD."""
        async def mock_hanging_offers():
            await asyncio.sleep(0.5)
            return {"status": "success", "offers": []}

        result = asyncio.run(
            recommend_price(
                mock_hanging_offers,
                current_price=Decimal("5000.00"),
                min_price=Decimal("4000.00"),
                timeout_s=0.05,  # Таймаут меньше задержки
            )
        )

        self.assertEqual(result["price"], Decimal("5000.00"))
        self.assertEqual(result["decision"], "HOLD")
        self.assertIn("таймаут", result["reason"].lower())

    def test_floor_rounding_to_kopeck(self):
        """3. Граничный случай: проверка округления именно ВНИЗ (ROUND_FLOOR)."""
        async def mock_offers():
            # 100.05 * 0.985 = 98.54925 -> при обычном round было бы 98.55, при floor должно быть 98.54
            return {
                "status": "success",
                "offers": [
                    {"seller": "COMP", "price": Decimal("100.05"), "delivery_days": 1},
                ],
            }

        result = asyncio.run(
            recommend_price(
                mock_offers,
                current_price=Decimal("100.00"),
                min_price=Decimal("50.00"),
            )
        )

        self.assertEqual(result["price"], Decimal("98.54"))
        self.assertEqual(result["decision"], "APPLY")

    def test_deviation_over_30_percent_triggers_review(self):
        """4. Граничный случай: рекомендация падает более чем на 30% -> REVIEW."""
        async def mock_offers():
            # Конкурент демпингует: 1000 * 0.985 = 985.00
            return {
                "status": "success",
                "offers": [
                    {"seller": "DUMP", "price": Decimal("1000.00"), "delivery_days": 2},
                ],
            }

        # Текущая цена 2000.00, падение до 985.00 составляет > 50%
        result = asyncio.run(
            recommend_price(
                mock_offers,
                current_price=Decimal("2000.00"),
                min_price=Decimal("500.00"),
            )
        )

        self.assertEqual(result["price"], Decimal("985.00"))
        self.assertEqual(result["decision"], "REVIEW")
        self.assertIn("превышает 30%", result["reason"])

    def test_respects_min_price_floor(self):
        """5. Защита от ухода ниже min_price."""
        async def mock_offers():
            return {
                "status": "success",
                "offers": [
                    {"seller": "CHEAP", "price": Decimal("3000.00"), "delivery_days": 1},
                ],
            }

        # 3000 * 0.985 = 2955.00, но min_price = 3500.00
        result = asyncio.run(
            recommend_price(
                mock_offers,
                current_price=Decimal("3600.00"),
                min_price=Decimal("3500.00"),
            )
        )

        self.assertEqual(result["price"], Decimal("3500.00"))
        self.assertEqual(result["decision"], "APPLY")


if __name__ == "__main__":
    unittest.main()