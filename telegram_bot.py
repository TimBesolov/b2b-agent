from __future__ import annotations

import logging

from telethon import TelegramClient, events

from config import settings
from orchestrator import run_agent

logger = logging.getLogger(__name__)


async def start_bot() -> None:
    """
    Простой Telegram-бот для приёма запросов клиентов.
    Использует bot_token и отвечает итоговым коммерческим предложением.
    """
    if not (settings.telegram_api_id and settings.telegram_api_hash and settings.telegram_bot_token):
        logger.error("Telegram bot credentials are not configured")
        return

    client = TelegramClient(
        "b2b_agent_bot",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
    ).start(bot_token=settings.telegram_bot_token)

    @client.on(events.NewMessage(pattern="/start"))
    async def handler_start(event: events.NewMessage.Event) -> None:  # type: ignore[override]
        await event.respond(
            "Здравствуйте! Я B2B-агент по продаже стройматериалов.\n"
            "Опишите ваш запрос, например:\n"
            "«Нужны кровельные сэндвич-панели 150мм минвата: 6500мм - 14 шт; "
            "6000 мм - 11 шт. Доставка в Калининград. Цвет графит.»"
        )

    @client.on(events.NewMessage)
    async def handler_message(event: events.NewMessage.Event) -> None:  # type: ignore[override]
        text = event.raw_text or ""
        if text.startswith("/"):
            return

        await event.respond("Принял запрос, формирую коммерческое предложение...")
        try:
            proposal = run_agent(text)
            await event.respond(proposal)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Ошибка при обработке запроса: %s", exc)
            await event.respond("Произошла ошибка при формировании предложения, заявка передана менеджеру.")

    logger.info("Telegram bot started.")
    await client.run_until_disconnected()






