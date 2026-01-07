from __future__ import annotations

import logging
from typing import Any, Dict, List

from tools import (
    search_suppliers_db,
    send_rfq_to_supplier,
    parse_supplier_response,
    calculate_total_price,
    generate_proposal,
    escalate_to_human,
)

logger = logging.getLogger(__name__)


def parse_request(user_message: str) -> Dict[str, Any]:
    """
    Простейший парсер запроса клиента.
    Для MVP заточен под сэндвич-панели (кровельные и стеновые).
    """
    text = user_message.lower()

    # Тип панели: кровельная / стеновая
    if "стенов" in text:
        product_type = "стеновая сэндвич-панель"
    else:
        product_type = "кровельная сэндвич-панель"

    # Материал утеплителя
    if "минват" in text or "минерал" in text:
        material = "минвата"
    elif "пенополистирол" in text or "ппс" in text:
        material = "пенополистирол"
    else:
        material = None

    # Толщина (первая найденная "XX мм" или из формата "150х1190х6700")
    import re

    thickness = None
    dimensions_list = None
    
    # Парсинг формата "150х1190х6700" или "150x1190x6700" (толщина x ширина x длина)
    dim_match = re.search(r"(\d+)\s*[хx]\s*(\d+)\s*[хx]\s*(\d+)", text)
    if dim_match:
        try:
            thickness_val = float(dim_match.group(1))
            width_val = float(dim_match.group(2))
            length_val = float(dim_match.group(3))
            thickness = thickness_val
            # Сохраняем размеры для расчёта площади
            dimensions_list = [{"length": int(length_val), "width": int(width_val), "qty": 1}]
        except (ValueError, IndexError):
            pass
    
    # Если не нашли через формат "150х1190х6700", ищем "XX мм"
    if thickness is None:
        m_th = re.search(r"(\d+)\s*мм", text)
        if m_th:
            try:
                thickness = float(m_th.group(1))
            except ValueError:
                thickness = None

    # Площадь: поддерживаем разные варианты записи
    total_area_m2 = None
    # Паттерны для площади: "250 кв", "250 м2", "250 м²", "250 м.кв.", "250 м кв",
    # "250 метров квадратных", "250 квадратных метров", "250 sq.m", "250 sqm", "250 square meters"
    area_patterns = [
        r"(\d+(?:[.,]\d+)?)\s*(?:кв|м2|м²|м\.кв\.|м\s*кв)",
        r"(\d+(?:[.,]\d+)?)\s*(?:метров?\s*квадратных|квадратных\s*метров?)",
        r"(\d+(?:[.,]\d+)?)\s*(?:sq\.?\s*m|sqm|square\s*meters?)",
    ]
    for pattern in area_patterns:
        m_area = re.search(pattern, text, re.IGNORECASE)
        if m_area:
            try:
                total_area_m2 = float(m_area.group(1).replace(",", "."))
                break
            except ValueError:
                continue

    # Если нашли размеры через формат "150х1190х6700", используем их
    # Иначе проверяем старый формат "6500мм - 14 шт; 6000 мм - 11 шт"
    final_dimensions = dimensions_list
    if not final_dimensions:
        if "6500" in text and "6000" in text:
            # Старый формат для демо
            final_dimensions = [
                {"length": 6500, "qty": 14},
                {"length": 6000, "qty": 11},
            ]
        else:
            # Парсинг формата "6700мм - 1 шт" или "6700 мм x 1"
            dim_parts = re.findall(r"(\d+)\s*мм\s*(?:[-xх]\s*)?(\d+)\s*(?:шт|штук)", text)
            if dim_parts:
                final_dimensions = [
                    {"length": int(length), "qty": int(qty)} for length, qty in dim_parts
                ]
    
    parsed = {
        "product_type": product_type,
        "material": material,
        "thickness": thickness,
        "dimensions": final_dimensions,
        "color": "графит" if "графит" in text else None,
        "delivery_region": "Калининград" if "калининград" in text else None,
        "deadline": "как можно скорее",
        "total_area_m2": total_area_m2,
    }
    logger.info("Parsed request: %s", parsed)
    return parsed


def plan_and_execute(spec: Dict[str, Any]) -> Dict[str, Any]:
    """
    Планировщик + исполнитель в одной функции.
    1) Ищем поставщиков.
    2) Отправляем RFQ.
    3) Парсим ответы.
    4) Выбираем лучшее предложение.
    """
    suppliers = search_suppliers_db(
        {
            "product_type": spec.get("product_type"),
            "material": spec.get("material"),
            "region": spec.get("delivery_region"),
        }
    )

    if not suppliers:
        escalate_to_human(
            "Не найдено ни одного поставщика",
            {"spec": spec}
        )
        return {}

    offers: List[Dict[str, Any]] = []
    from db import get_db, Supplier
    db = get_db()
    try:
        for supplier in suppliers:
            supplier_obj = db.query(Supplier).filter_by(id=supplier["id"]).first()
            if supplier_obj and supplier_obj.has_price_list:
                # Для поставщиков с прайс-листом рассчитываем цену из БД
                from tools import _calculate_price_from_db
                from tools import ClientSpecification
                calc = _calculate_price_from_db(db, supplier_obj, ClientSpecification(**spec))
                if calc:
                    parsed_offer = {
                        "supplier_id": supplier["id"],
                        "supplier_name": supplier["name"],
                        "reliability_score": supplier["reliability_score"],
                        "price": calc["total"],
                        "lead_time_days": 25,  # По умолчанию для прайс-листа
                        "contact": supplier.get("contact_api", ""),
                        "raw": f"Расчет на основе прайс-листа: {calc['total']:.0f} руб.",
                    }
                    offers.append(parsed_offer)
                    continue
            
            # Для поставщиков без прайс-листа отправляем RFQ
            raw_response = send_rfq_to_supplier(
                supplier_id=supplier["id"], full_specification=spec
            )
            parsed_offer = parse_supplier_response(response_text=raw_response)
            parsed_offer["supplier_id"] = supplier["id"]
            parsed_offer["supplier_name"] = supplier["name"]
            parsed_offer["reliability_score"] = supplier["reliability_score"]
            offers.append(parsed_offer)
    finally:
        db.close()

    try:
        best = calculate_total_price(offers=offers)
    except Exception as exc:  # noqa: BLE001
        escalate_to_human(
            f"Ошибка при выборе лучшего предложения: {exc}",
            {}
        )
        return {}

    return best


def run_agent(user_message: str) -> str:
    """
    Запускает полный сценарий агента без LangGraph и возвращает итоговое КП.
    """
    spec = parse_request(user_message)
    best_offer = plan_and_execute(spec)
    if not best_offer:
        return "Не удалось сформировать предложение, заявка передана менеджеру."

    proposal = generate_proposal(client_spec=spec, best_offer=best_offer)
    return proposal




