from __future__ import annotations

import asyncio
import logging

from config import settings
from db import init_db
from orchestrator import run_agent
from telegram_bot import start_bot
from telegram_monitor import monitor_loop

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def demo_cli() -> None:
    """
    Простейший CLI-сценарий для проверки end-to-end без Telegram.
    """
    init_db(seed_demo=True)
    text = (
        "Нужны кровельные сэндвич-панели 150мм минвата: 6500мм - 14 шт; "
        "6000 мм - 11 шт. Доставка в Калининград. Цвет графит."
    )
    proposal = run_agent(text)
    print("=== Итоговое КП ===")
    print(proposal)


async def run_telegram_services() -> None:
    """
    Запускает Telegram-бота и монитор в параллельных задачах.
    """
    init_db(seed_demo=True)

    tasks = []
    tasks.append(asyncio.create_task(start_bot()))
    tasks.append(asyncio.create_task(monitor_loop()))

    await asyncio.gather(*tasks)


if __name__ == "__main__":
    # По умолчанию просто демонстрация CLI.
    demo_cli()
    # Для запуска Telegram-сервисов замените на:
    # asyncio.run(run_telegram_services())




