from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from telethon import TelegramClient
from telethon.tl.types import Message

from config import settings
from db import get_db, ProcessedTelegramPost, Supplier

logger = logging.getLogger(__name__)


async def fetch_telegram_posts(
    client: TelegramClient,
    channel_username: str,
    hours_back: int,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    """
    Извлекает посты из канала за последние N часов.
    Возвращает список словарей с полями: 'id', 'text', 'date'.
    """
    since = datetime.now(timezone.utc) - timedelta(hours=hours_back)
    posts: List[Dict[str, Any]] = []

    async for msg in client.iter_messages(channel_username, limit=limit):
        if not isinstance(msg, Message):
            continue
        if msg.date.replace(tzinfo=timezone.utc) < since:
            break
        posts.append({"id": msg.id, "text": msg.message or "", "date": msg.date})

    return posts


def simple_analyze_post_for_supplies(post_text: str, keywords: List[str]) -> Dict[str, Any]:
    """
    Простейший анализ поста на релевантность.
    Ищет ключевые слова и контакт (телефон или @username).
    """
    lower = post_text.lower()
    is_relevant = any(k.lower() in lower for k in keywords)

    contact = None
    # Поиск телефона
    import re

    phone_match = re.search(r"(\+7[\d\s\-()]{10,})", post_text)
    if phone_match:
        contact = phone_match.group(1)
    # Поиск @username
    if not contact:
        at_match = re.search(r"@([A-Za-z0-9_]{3,})", post_text)
        if at_match:
            contact = "telegram:@" + at_match.group(1)

    result = {
        "is_relevant": is_relevant,
        "product": "стройматериалы" if is_relevant else "",
        "price": "",
        "contact": contact,
    }
    return result


async def process_channel(client: TelegramClient, channel_username: str) -> None:
    """
    Обрабатывает один канал: получает новые посты, фильтрует релевантные и добавляет поставщиков.
    """
    db = get_db()
    try:
        posts = await fetch_telegram_posts(client, channel_username, hours_back=1, limit=50)
        for post in posts:
            text = post["text"]
            if not text:
                continue

            # Дедупликация по хэшу
            h = hashlib.sha256(f"{channel_username}:{post['id']}:{text}".encode("utf-8")).hexdigest()
            if db.query(ProcessedTelegramPost).filter_by(hash=h).first():
                continue

            analysis = simple_analyze_post_for_supplies(text, settings.monitor_keywords)
            processed = ProcessedTelegramPost(
                channel=channel_username,
                post_id=post["id"],
                date=post["date"],
                hash=h,
            )
            db.add(processed)

            if analysis["is_relevant"]:
                # Простейшая логика добавления нового "поставщика"
                supplier = Supplier(
                    name=f"Поставщик из {channel_username} #{post['id']}",
                    contact_api=analysis["contact"] or f"telegram:{channel_username}",
                    specialization=analysis["product"],
                    region="Россия",
                    reliability_score=0.5,
                )
                db.add(supplier)
                logger.info(
                    "Найден новый потенциальный поставщик в канале %s: %s",
                    channel_username,
                    supplier.contact_api,
                )

        db.commit()
    finally:
        db.close()


async def monitor_loop() -> None:
    """
    Основной цикл мониторинга Telegram-каналов.
    Запускается раз в settings.monitor_interval_seconds.
    """
    if not (settings.telegram_api_id and settings.telegram_api_hash):
        logger.warning("Telegram API credentials are not set, monitor_loop disabled.")
        return

    client = TelegramClient(
        "b2b_agent_monitor",
        api_id=settings.telegram_api_id,
        api_hash=settings.telegram_api_hash,
    )

    await client.start()
    try:
        while True:
            for channel in settings.monitor_channels:
                try:
                    await process_channel(client, channel)
                except Exception as exc:  # noqa: BLE001
                    logger.exception("Ошибка при обработке канала %s: %s", channel, exc)

            await asyncio.sleep(settings.monitor_interval_seconds)
    finally:
        await client.disconnect()




 

