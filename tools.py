from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, Dict, List

from sqlalchemy import or_, func, String, cast

from db import get_db, Supplier, SupplierOffer, CommunicationTemplate, SupplierPrice

logger = logging.getLogger(__name__)


@dataclass
class ClientSpecification:
    product_type: str
    material: str | None = None
    thickness: float | None = None
    dimensions: list[dict] | None = None
    color: str | None = None
    delivery_region: str | None = None
    deadline: str | None = None
    total_area_m2: float | None = None

    def to_human_readable(self) -> str:
        parts: list[str] = [self.product_type]
        if self.material:
            parts.append(f"материал: {self.material}")
        if self.thickness:
            parts.append(f"толщина: {self.thickness} мм")
        if self.dimensions:
            dim_str = "; ".join(
                f"{d.get('length')} мм - {d.get('qty')} шт" for d in self.dimensions
            )
            parts.append(f"размеры: {dim_str}")
        if self.color:
            parts.append(f"цвет: {self.color}")
        if self.delivery_region:
            parts.append(f"доставка: {self.delivery_region}")
        if self.deadline:
            parts.append(f"срок: {self.deadline}")
        return ", ".join(parts)


def search_suppliers_db(query: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Ищет поставщиков в БД по специализации и региону.
    query: {'product_type': str, 'material': str | None, 'region': str | None}
    Возвращает список словарей с данными поставщиков.
    """
    db = get_db()
    try:
        base_query = db.query(Supplier)
        q = base_query
        product_type = (query.get("product_type") or "").lower()
        region = query.get("region") or ""

        # Для демонстрации парсера SteelPanel:
        # если ищем сэндвич-панели, сначала вернём только SteelPanel.
        if "сэндвич" in product_type:
            steel = db.query(Supplier).filter_by(name="SteelPanel").first()
            if steel:
                return [
                    {
                        "id": steel.id,
                        "name": steel.name,
                        "contact_api": steel.contact_api,
                        "specialization": steel.specialization,
                        "region": steel.region,
                        "reliability_score": steel.reliability_score,
                        "has_price_list": steel.has_price_list if hasattr(steel, 'has_price_list') else False,
                    }
                ]

        # Небольшая "размазывающая" логика под сэндвич-панели,
        # чтобы демо-поставщики точно находились.
        if product_type:
            if "сэндвич" in product_type:
                like_pattern = "%сэндвич%"
            else:
                like_pattern = f"%{product_type}%"
            q = q.filter(Supplier.specialization.ilike(like_pattern))

        if region:
            region_like = f"%{region}%"
            q = q.filter(Supplier.region.ilike(region_like))

        suppliers = q.all()

        # Если строгий фильтр не дал результатов — вернём всех для MVP.
        if not suppliers:
            suppliers = base_query.all()

        return [
            {
                "id": s.id,
                "name": s.name,
                "contact_api": s.contact_api,
                "specialization": s.specialization,
                "region": s.region,
                "reliability_score": s.reliability_score,
                "has_price_list": s.has_price_list if hasattr(s, 'has_price_list') else False,
            }
            for s in suppliers
        ]
    finally:
        db.close()


def send_rfq_to_supplier(supplier_id: int, full_specification: Dict[str, Any]) -> str:
    """
    Отправляет запрос КП поставщику.
    В MVP просто логирует/эмулирует отправку и возвращает текст "ответа поставщика".
    """
    db = get_db()
    try:
        supplier = db.query(Supplier).filter_by(id=supplier_id).first()
        if not supplier:
            raise ValueError(f"Supplier {supplier_id} not found")

        template = db.query(CommunicationTemplate).filter_by(name="rfq_default").first()
        spec_hr = ClientSpecification(**full_specification).to_human_readable()
        body = template.body.format(specification=spec_hr) if template else spec_hr

        logger.info("Sending RFQ to supplier %s via %s", supplier.name, supplier.contact_api)
        logger.debug("RFQ body:\n%s", body)

        # Если у поставщика есть прайс-лист в БД — считаем цену на основе прайса
        total_price_text = "326590"  # запасной вариант
        calc = _calculate_price_from_db(
            db, supplier, ClientSpecification(**full_specification)
        )
        if calc is not None:
            total_price_text = f"{calc['total']:.0f}"

        # В реальной системе здесь был бы вызов email/Telegram/API.
        mock_response = (
            f"Коммерческое предложение от {supplier.name}: "
            f"цена {total_price_text} руб., срок 25 дней, контакт {supplier.contact_api}"
        )
        return mock_response
    finally:
        db.close()


def parse_supplier_response(response_text: str) -> Dict[str, Any]:
    """
    Простейший парсер текста ответа поставщика.
    Извлекает цену (целое/десятичное число) и срок в днях.
    """
    price_match = re.search(r"(\d[\d\s]{3,})\s*руб", response_text, re.IGNORECASE)
    days_match = re.search(r"(\d+)\s*дн", response_text, re.IGNORECASE)

    price: float | None = None
    if price_match:
        raw = price_match.group(1).replace(" ", "")
        try:
            price = float(raw)
        except ValueError:
            price = None

    lead_time_days: int | None = None
    if days_match:
        try:
            lead_time_days = int(days_match.group(1))
        except ValueError:
            lead_time_days = None

    contact_match = re.search(r"(тел\.?|phone|контакт)\s*[:\-]?\s*(\S+)", response_text, re.IGNORECASE)
    contact = contact_match.group(2) if contact_match else None

    return {
        "price": price,
        "lead_time_days": lead_time_days,
        "contact": contact,
        "raw": response_text,
    }


def calculate_total_price(offers: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Сравнивает предложения и выбирает лучшее по минимальной цене.
    Ожидает список словарей с ключами: 'supplier', 'price', 'lead_time_days', 'reliability_score'.
    """
    valid_offers = [o for o in offers if o.get("price") is not None]
    if not valid_offers:
        raise ValueError("Нет валидных предложений для сравнения")

    # Для MVP: минимальная цена. В будущем можно добавить сложную формулу.
    best = min(valid_offers, key=lambda o: o["price"])
    return best


def generate_proposal(client_spec: Dict[str, Any], best_offer: Dict[str, Any]) -> str:
    """
    Формирует итоговое коммерческое предложение для клиента в текстовом виде.
    Для SteelPanel дополнительно показывает расчёт: цена за м², площадь, итог.
    """
    spec = ClientSpecification(**client_spec)
    supplier_name = best_offer.get("supplier_name", "Поставщик")
    price = best_offer.get("price")
    lead_time = best_offer.get("lead_time_days")
    contact = best_offer.get("contact")

    base_text = (
        f"Итоговое предложение по запросу: {spec.to_human_readable()}\n\n"
        f"Лучший вариант: {supplier_name}\n"
        f"Цена: {price:.0f} руб.\n"
        f"Срок поставки: {lead_time} дней\n"
        f"Контакт: {contact}\n"
    )

    # Для поставщиков с прайс-листом добавляем breakdown расчёта
    breakdown = ""
    from db import get_db, Supplier  # локальный импорт, чтобы избежать циклов

    db = get_db()
    try:
        supplier = db.query(Supplier).filter_by(name=supplier_name).first()
        if supplier and supplier.has_price_list:
            calc = _calculate_price_from_db(db, supplier, spec)
            if calc:
                breakdown = (
                    "\nРасчёт:\n"
                    f"- Площадь: {calc['area_m2']:.2f} м²\n"
                    f"- Цена за м²: {calc['price_per_m2']:.0f} руб.\n"
                    f"- Итоговая стоимость: {calc['total']:.0f} руб.\n"
                )
    finally:
        db.close()

    return base_text + breakdown


def escalate_to_human(reason: str, context: Dict[str, Any] | None = None) -> str:
    """
    Эскалирует ситуацию человеку (в MVP — лог в консоль / Telegram в будущем).
    """
    logger.warning("Эскалация к человеку: %s | Context: %s", reason, context)
    # Здесь можно реализовать отправку сообщения в Telegram-чат ответственного.
    return f"Эскалация отправлена человеку. Причина: {reason}"


def _normalize_word(word: str) -> list[str]:
    """Нормализует слово и возвращает список вариантов для поиска (включая синонимы)"""
    word_lower = word.lower().strip()
    variants = [word_lower]
    
    # Синонимы и сокращения
    synonyms = {
        "ппс": ["пенополистирол", "пенополистирол", "ппс"],
        "пенополистирол": ["пенополистирол", "ппс"],
        "минвата": ["минвата", "минеральная вата", "базальтовая минвата"],
        "минеральная вата": ["минвата", "минеральная вата"],
    }
    
    if word_lower in synonyms:
        variants.extend(synonyms[word_lower])
    
    # Варианты без окончаний (для русских слов)
    if len(word_lower) > 3:
        variants.append(word_lower[:-1])  # Без последнего символа
        variants.append(word_lower[:-2])  # Без последних двух символов
    
    return list(set(variants))  # Убираем дубликаты


def _word_matches(text: str, word: str) -> bool:
    """Проверяет, встречается ли слово в тексте (с учётом разных окончаний и синонимов)"""
    text_lower = text.lower()
    variants = _normalize_word(word)
    
    # Проверяем все варианты слова
    for variant in variants:
        if variant in text_lower:
            return True
    return False


def search_catalog(query: str) -> Dict[str, Any]:
    """
    Простой "гугл-поиск" по нашей БД.
    Ищет по поставщикам и прайсу SteelPanel по подстроке (регистр не важен).
    Разбивает запрос на слова и ищет совпадения по каждому слову.
    """
    db = get_db()
    try:
        q_like = f"%{query.lower()}%"
        print(f"[DEBUG] Search query: '{query}' -> pattern: '{q_like}'")  # Явный вывод для отладки
        logger.info("Search query: '%s' -> pattern: '%s'", query, q_like)

        # Проверяем, что данные есть в БД
        total_suppliers = db.query(Supplier).count()
        print(f"[DEBUG] Total suppliers in DB: {total_suppliers}")
        if total_suppliers > 0:
            sample_regions = db.query(Supplier.region).filter(Supplier.region.isnot(None)).all()
            print(f"[DEBUG] Sample regions in DB: {[r[0] for r in sample_regions[:5]]}")
        
        # Разбиваем запрос на слова и разделяем на числа и текст
        raw_words = [w.strip() for w in query.split() if w.strip()]
        query_text_words = []  # Текстовые слова
        query_numbers = []  # Числовые значения
        
        for word in raw_words:
            try:
                num = int(word)
                query_numbers.append(num)
            except ValueError:
                query_text_words.append(word.lower())
        
        # SQLite может некорректно работать с func.lower() для кириллицы
        # Поэтому получаем все поставщики и фильтруем в Python
        all_suppliers = db.query(Supplier).all()
        
        suppliers = []
        for s in all_suppliers:
            # Собираем все текстовые поля поставщика в одну строку для поиска
            search_text = " ".join([
                s.name or "",
                s.specialization or "",
                s.region or "",
                s.contact_api or "",
            ]).lower()
            
            # Проверяем текстовые слова (если есть)
            text_match = True
            if query_text_words:
                text_match = all(_word_matches(search_text, word) for word in query_text_words)
            
            # Для поставщиков числа не проверяем (они не имеют числовых полей для поиска)
            if text_match:
                suppliers.append(s)
        
        suppliers = sorted(suppliers, key=lambda s: s.name or "")
        print(f"[DEBUG] Found {len(suppliers)} suppliers for query '{query}' (text words: {query_text_words}, numbers: {query_numbers})")
        logger.info("Found %d suppliers", len(suppliers))

        # Для поиска по ценам: учитываем и текстовые слова, и числа (толщину И ширину)
        # Если запрос только из чисел, делаем точный SQL-запрос для эффективности
        if query_numbers and not query_text_words:
            # Только числа - используем SQL для предварительной фильтрации
            # Получаем записи, где хотя бы одно число совпадает, затем фильтруем в Python
            all_prices_with_suppliers = (
                db.query(SupplierPrice, Supplier)
                .join(Supplier, Supplier.id == SupplierPrice.supplier_id)
                .filter(
                    or_(
                        SupplierPrice.thickness_mm.in_(query_numbers),
                        SupplierPrice.width_mm.in_(query_numbers),
                    )
                )
                .all()
            )
        else:
            # Есть текстовые слова - получаем больше записей для фильтрации
            all_prices_with_suppliers = (
                db.query(SupplierPrice, Supplier)
                .join(Supplier, Supplier.id == SupplierPrice.supplier_id)
                .limit(200)
                .all()
            )
        
        # Маппинг для понятных названий типов панелей
        panel_type_names = {
            "wall_1190": "стеновая 1190",
            "wall_1000": "стеновая 1000",
            "roof_1000": "кровельная 1000",
        }
        
        prices = []
        for price, supplier in all_prices_with_suppliers:
            # Проверяем текстовые слова (если есть)
            text_match = True
            if query_text_words:
                search_text = " ".join([
                    panel_type_names.get(price.panel_type, price.panel_type or ""),
                    str(price.width_mm),  # Добавляем ширину в текстовый поиск
                    price.insulation or "",
                    supplier.name or "",
                    supplier.region or "",
                    supplier.specialization or "",
                ]).lower()
                text_match = all(_word_matches(search_text, word) for word in query_text_words)
            
            # Проверяем числа
            # Если запрос только из чисел, SQL уже отфильтровал, пропускаем проверку
            number_match = True
            if query_numbers:
                if len(query_numbers) == 1:
                    # Одно число - может быть либо толщиной, либо шириной
                    number_match = (
                        price.thickness_mm in query_numbers
                        or price.width_mm in query_numbers
                    )
                else:
                    # Несколько чисел - все должны соответствовать (одно - толщина, другое - ширина)
                    # Проверяем, что все числа из запроса присутствуют в записи
                    price_numbers = {price.thickness_mm, price.width_mm}
                    number_match = all(num in price_numbers for num in query_numbers)
            
            # Оба условия должны выполняться (AND)
            if text_match and number_match:
                prices.append(price)
            if len(prices) >= 50:  # Ограничиваем результат
                break
        
        print(f"[DEBUG] Found {len(prices)} prices for query '{query}'")
        logger.info("Found %d prices", len(prices))
        
        # Дополнительно: если найден поставщик, показываем его цены, которые соответствуют запросу
        # Это полезно, когда ищут по региону или имени, но хотят увидеть прайс
        if suppliers and (query_text_words or query_numbers):
            supplier_ids_found = [s.id for s in suppliers]
            existing_price_ids = {p.id for p in prices}
            
            # Находим цены для найденных поставщиков и фильтруем их по запросу
            if supplier_ids_found:
                additional_prices_with_suppliers = (
                    db.query(SupplierPrice, Supplier)
                    .join(Supplier, Supplier.id == SupplierPrice.supplier_id)
                    .filter(SupplierPrice.supplier_id.in_(supplier_ids_found))
                    .limit(100)
                    .all()
                )
                
                # Маппинг для понятных названий типов панелей
                panel_type_names = {
                    "wall_1190": "стеновая 1190",
                    "wall_1000": "стеновая 1000",
                    "roof_1000": "кровельная 1000",
                }
                
                # Фильтруем дополнительные цены по запросу
                for price, supplier in additional_prices_with_suppliers:
                    if price.id in existing_price_ids:
                        continue  # Уже есть в результатах
                    
                    # Проверяем текстовые слова
                    text_match = True
                    if query_text_words:
                        search_text = " ".join([
                            panel_type_names.get(price.panel_type, price.panel_type or ""),
                            str(price.width_mm),  # Добавляем ширину в текстовый поиск
                            price.insulation or "",
                            supplier.name or "",
                            supplier.region or "",
                            supplier.specialization or "",
                        ]).lower()
                        text_match = all(_word_matches(search_text, word) for word in query_text_words)
                    
                    # Проверяем числа
                    number_match = True
                    if query_numbers:
                        if len(query_numbers) == 1:
                            # Одно число - может быть либо толщиной, либо шириной
                            number_match = (
                                price.thickness_mm in query_numbers
                                or price.width_mm in query_numbers
                            )
                        else:
                            # Несколько чисел - все должны соответствовать (одно - толщина, другое - ширина)
                            price_numbers = {price.thickness_mm, price.width_mm}
                            number_match = all(num in price_numbers for num in query_numbers)
                    
                    # Оба условия должны выполняться
                    if text_match and number_match:
                        prices.append(price)
                        existing_price_ids.add(price.id)
                    if len(prices) >= 50:  # Ограничиваем результат
                        break
                
                logger.info("Added additional prices from found suppliers (filtered by query)")

        # Отладочная информация: показываем, какие регионы есть в БД
        all_regions = db.query(Supplier.region).distinct().all()
        logger.info("All regions in DB: %s", [r[0] for r in all_regions if r[0]])
        
        # Создаём словарь supplier_id -> supplier_name для быстрого доступа
        supplier_names = {s.id: s.name for s in suppliers}
        # Если есть цены от поставщиков, которых нет в suppliers, загружаем их
        price_supplier_ids = {p.supplier_id for p in prices}
        missing_supplier_ids = price_supplier_ids - set(supplier_names.keys())
        if missing_supplier_ids:
            missing_suppliers = db.query(Supplier).filter(Supplier.id.in_(list(missing_supplier_ids))).all()
            supplier_names.update({s.id: s.name for s in missing_suppliers})
        
        result = {
            "query": query,
            "suppliers_count": len(suppliers),
            "prices_count": len(prices),
            "suppliers": [
                {
                    "id": s.id,
                    "name": s.name,
                    "contact_api": s.contact_api,
                    "specialization": s.specialization,
                    "region": s.region,
                    "reliability_score": s.reliability_score,
                }
                for s in suppliers
            ],
            "prices": [
                {
                    "id": p.id,  # Добавляем ID для возможности удаления
                    "supplier_id": p.supplier_id,
                    "supplier_name": supplier_names.get(p.supplier_id, "Неизвестный поставщик"),
                    "panel_type": p.panel_type,
                    "thickness_mm": p.thickness_mm,
                    "insulation": p.insulation,
                    "width_mm": p.width_mm,
                    "price_rub_m2": p.price_rub_m2,
                    "min_order_m2": p.min_order_m2,
                }
                for p in prices
            ],
        }
        logger.info("Returning result: %d suppliers, %d prices", result["suppliers_count"], result["prices_count"])
        return result
    finally:
        db.close()


def _calculate_price_from_db(
    db,
    supplier: Supplier,
    spec: ClientSpecification,
) -> dict | None:
    """
    Рассчитывает общую стоимость заказа на основе прайса в БД.
    Работает для любого поставщика, у которого has_price_list=True.
    Для сэндвич-панелей:
    - кровельные панели -> таблица roof_1000;
    - стеновые панели -> таблица wall_1190 или wall_1000 (в зависимости от ширины);
    - если материал не указан, для стеновых берём минвату.
    """
    # Проверяем, есть ли у поставщика прайс-лист в БД
    if not supplier.has_price_list:
        return None
    if not spec.thickness:
        return None

    # Определяем тип панели и ширину
    product = spec.product_type.lower()
    width_from_spec = None
    if spec.dimensions:
        # Берём ширину из первого элемента dimensions, если она указана
        for d in spec.dimensions:
            if d.get("width"):
                width_from_spec = int(d.get("width"))
                break
    
    if "стенов" in product:
        # Для стеновых: если ширина 1000, то wall_1000, иначе wall_1190
        if width_from_spec == 1000:
            panel_type = "wall_1000"
        else:
            panel_type = "wall_1190"  # По умолчанию 1190
    else:
        # Кровельные всегда 1000
        panel_type = "roof_1000"

    # Выбор утеплителя для прайса
    insulation = "минвата"
    if spec.material:
        if "пенополист" in spec.material.lower() or "ппс" in spec.material.lower():
            insulation = "ППС"

    # Ищем строку прайса: нужная толщина и утеплитель.
    requested_thickness = int(spec.thickness)
    price_row = (
        db.query(SupplierPrice)
        .filter_by(
            supplier_id=supplier.id,
            panel_type=panel_type,
            thickness_mm=requested_thickness,
            insulation=insulation,
        )
        .first()
    )
    
    # Fallback: если точной толщины нет, берём ближайшую
    chosen_thickness = requested_thickness

    if not price_row:
        all_thicknesses = (
            db.query(SupplierPrice.thickness_mm)
            .filter_by(
                supplier_id=supplier.id,
                panel_type=panel_type,
                insulation=insulation,
            )
            .distinct()
            .all()
        )
        if not all_thicknesses:
            return None
        
        # Находим ближайшую толщину
        available = [t[0] for t in all_thicknesses]
        closest = min(available, key=lambda x: abs(x - requested_thickness))
        logger.info(
            "Точная толщина %d мм не найдена, используем ближайшую: %d мм",
            requested_thickness,
            closest,
        )
        
        chosen_thickness = closest

        price_row = (
            db.query(SupplierPrice)
            .filter_by(
                supplier_id=supplier.id,
                panel_type=panel_type,
                thickness_mm=closest,
                insulation=insulation,
            )
            .first()
        )
        if not price_row:
            return None

    price_per_m2 = price_row.price_rub_m2

    # Площадь: если задана общая площадь, используем её в приоритете,
    # иначе считаем из размеров (длина * ширина * кол-во)
    total_area_m2 = 0.0
    if spec.total_area_m2 and spec.total_area_m2 > 0:
        total_area_m2 = spec.total_area_m2
    elif spec.dimensions:
        for d in spec.dimensions:
            length_mm = d.get("length")
            width_mm = d.get("width")  # Если ширина указана в запросе, используем её
            qty = d.get("qty", 0)
            if not length_mm or not qty:
                continue
            # Если ширина не указана в запросе, используем из прайса
            if width_mm is None:
                width_mm = price_row.width_mm
            length_m = float(length_mm) / 1000.0
            width_m = float(width_mm) / 1000.0
            total_area_m2 += length_m * width_m * qty

    if total_area_m2 <= 0:
        return None

    total_price = total_area_m2 * price_per_m2
    logger.info(
        "SteelPanel price calculation: area=%.2f м2, price_per_m2=%.2f, total=%.2f",
        total_area_m2,
        price_per_m2,
        total_price,
    )
    return {
        "total": total_price,
        "area_m2": total_area_m2,
        "price_per_m2": price_per_m2,
        "thickness_mm": chosen_thickness,
        "panel_type": panel_type,
        "insulation": insulation,
    }



