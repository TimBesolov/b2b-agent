from __future__ import annotations

from datetime import datetime
from typing import Iterable

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Text,
    create_engine,
    func,
    Boolean,
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from config import settings

Base = declarative_base()


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    contact_api = Column(String, nullable=True)  # email/telegram/phone/API endpoint
    specialization = Column(String, nullable=True)
    region = Column(String, nullable=True)
    reliability_score = Column(Float, default=0.5)
    has_price_list = Column(Boolean, default=False)  # True если есть прайс-лист в БД, False если цены по запросу
    created_at = Column(DateTime, server_default=func.now())


class ProcessedTelegramPost(Base):
    __tablename__ = "processed_telegram_posts"

    id = Column(Integer, primary_key=True)
    channel = Column(String, nullable=False)
    post_id = Column(Integer, nullable=False)
    date = Column(DateTime, nullable=False)
    hash = Column(String, nullable=False, unique=True)


class MarketKeyword(Base):
    __tablename__ = "market_keywords"

    id = Column(Integer, primary_key=True)
    keyword = Column(String, nullable=False, unique=True)
    category = Column(String, nullable=True)


class CommunicationTemplate(Base):
    __tablename__ = "communication_templates"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)
    body = Column(Text, nullable=False)


class SupplierOffer(Base):
    __tablename__ = "supplier_offers"

    id = Column(Integer, primary_key=True)
    supplier_id = Column(Integer, nullable=False)
    product = Column(String, nullable=False)
    price = Column(Float, nullable=False)
    currency = Column(String, default="RUB")
    lead_time_days = Column(Integer, nullable=True)
    raw_response = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    is_active = Column(Boolean, default=True)


engine = create_engine(settings.database_url, echo=False, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class SupplierPrice(Base):
    """
    Универсальная таблица цен поставщиков, распарсенных из прайс-листов.
    Цена хранится за 1 м².
    Поддерживает сэндвич-панели и другие строительные материалы.
    """

    __tablename__ = "steelpanel_prices"  # Оставляем старое имя для обратной совместимости

    id = Column(Integer, primary_key=True)
    supplier_id = Column(Integer, nullable=False)
    panel_type = Column(String, nullable=True)  # wall_1190, wall_1000, roof_1000, или None для других товаров
    thickness_mm = Column(Integer, nullable=True)  # Для панелей - обязательное, для других товаров - опциональное
    insulation = Column(String, nullable=True)  # 'ППС', 'минвата' или None для других товаров
    width_mm = Column(Integer, nullable=True)  # Ширина панели или None
    product_name = Column(String, nullable=True)  # Название товара (для не-панелей)
    price_rub_m2 = Column(Float, nullable=False)  # Цена за м² или за единицу
    min_order_m2 = Column(Float, nullable=True)  # Минимальный заказ в м²
    created_at = Column(DateTime, server_default=func.now())

# Для обратной совместимости
SteelPanelPrice = SupplierPrice


def init_db(seed_demo: bool = True) -> None:
    """Создать таблицы и заполнить минимальными тестовыми данными для MVP."""
    Base.metadata.create_all(bind=engine)
    
    # Миграция: добавляем колонку has_price_list, если её нет
    db: Session = SessionLocal()
    try:
        from sqlalchemy import text
        # Пытаемся добавить колонку (если она уже есть, SQLite выдаст ошибку, которую мы проигнорируем)
        try:
            db.execute(text("ALTER TABLE suppliers ADD COLUMN has_price_list BOOLEAN DEFAULT 0"))
            db.commit()
            print("[INFO] Колонка has_price_list добавлена")
        except Exception as e:
            # Колонка уже существует или другая ошибка
            if "duplicate column" in str(e).lower() or "already exists" in str(e).lower():
                print("[INFO] Колонка has_price_list уже существует")
            else:
                print(f"[WARNING] Ошибка при добавлении колонки: {e}")
            db.rollback()
        
        # Обновляем существующих поставщиков: SteelPanel должен иметь has_price_list=True
        try:
            steelpanel = db.query(Supplier).filter_by(name="SteelPanel").first()
            if steelpanel and not steelpanel.has_price_list:
                steelpanel.has_price_list = True
                db.commit()
                print("[INFO] Обновлен флаг has_price_list для SteelPanel")
        except Exception as e:
            print(f"[WARNING] Ошибка при обновлении SteelPanel: {e}")
            db.rollback()
    except Exception as e:
        print(f"[WARNING] Общая ошибка при миграции: {e}")
        db.rollback()
    finally:
        db.close()
    
    if not seed_demo:
        return

    db: Session = SessionLocal()
    try:
        # Проверяем, есть ли уже поставщики в БД
        # Если есть, значит инициализация уже была выполнена, не добавляем демо-данные
        existing_suppliers_count = db.query(Supplier).count()
        if existing_suppliers_count > 0:
            print(f"[INFO] БД уже содержит {existing_suppliers_count} поставщиков, пропускаем добавление демо-данных")
            return
        
        # Добавим тестовых поставщиков (только если БД пустая)
        if not db.query(Supplier).filter_by(name="ООО СтройПанель").first():
            db.add(
                Supplier(
                    name="ООО СтройПанель",
                    contact_api="telegram:@stroypanel_manager",
                    specialization="кровельные сэндвич-панели",
                    region="Калининград",
                    reliability_score=0.8,
                )
            )

        if not db.query(Supplier).filter_by(name="Завод ПанельИндустрия").first():
            db.add(
                Supplier(
                    name="Завод ПанельИндустрия",
                    contact_api="email:sales@panelind.ru",
                    specialization="сэндвич-панели, утеплитель",
                    region="СЗФО",
                    reliability_score=0.7,
                )
            )

        # Поставщик по прайс-листу SteelPanel из PDF
        if not db.query(Supplier).filter_by(name="SteelPanel").first():
            steelpanel_supplier = Supplier(
                name="SteelPanel",
                contact_api=(
                    "phone:+7(495)120-30-23; "
                    "email:info@steelpan.ru; "
                    "site:https://SteelPan.ru"
                ),
                specialization=(
                    "стеновые и кровельные сэндвич-панели, "
                    "пенополистирол, базальтовая минвата"
                ),
                region="Москва, Центральный ФО",
                reliability_score=0.9,
                has_price_list=True,  # У SteelPanel есть прайс-лист в БД
            )
            db.add(steelpanel_supplier)

        db.commit()

        # После того как есть SteelPanel, инициализируем таблицу цен, если она пустая
        from sqlalchemy import select

        steelpanel = db.execute(
            select(Supplier).where(Supplier.name == "SteelPanel")
        ).scalar_one_or_none()

        if steelpanel and not db.query(SupplierPrice).first():
            _seed_steelpanel_prices(db, steelpanel.id)

        # Ключевые слова рынка
        if not db.query(MarketKeyword).first():
            demo_keywords: Iterable[MarketKeyword] = [
                MarketKeyword(keyword="сэндвич-панели", category="панели"),
                MarketKeyword(keyword="сэндвич панели", category="панели"),
                MarketKeyword(keyword="утеплитель", category="утеплитель"),
            ]
            db.add_all(list(demo_keywords))

        # Шаблон для запроса КП
        if not db.query(CommunicationTemplate).filter_by(name="rfq_default").first():
            rfq_template = CommunicationTemplate(
                name="rfq_default",
                body=(
                    "Добрый день!\n\n"
                    "Клиент интересуется следующим запросом:\n"
                    "{specification}\n\n"
                    "Просьба прислать коммерческое предложение с указанием:\n"
                    "- цены, \n- сроков производства и доставки, \n- условий оплаты.\n\n"
                    "С уважением, B2B-агент."
                ),
            )
            db.add(rfq_template)

        db.commit()
    finally:
        db.close()


def get_db() -> Session:
    return SessionLocal()


# ----- Внутренние функции сидирования прайса SteelPanel -----

STEELPANEL_PRICE_TEXT = """
СТЕНОВЫЕ СЭНДВИЧ-ПАНЕЛИ ШИРИНОЙ 1190 ММ
от 100 кв.м
Толщина, мм | ППС | Минеральная вата
50 | 1882 | 2118
60 | 1918 | 2192
80 | 1990 | 2340
100 | 2062 | 2488
120 | 2134 | 2637
150 | 2242 | 2859
180 | 2350 | 3018
200 | 2422 | 3230
250 | 2602 | 3600

СТЕНОВЫЕ СЭНДВИЧ-ПАНЕЛИ ШИРИНОЙ 1000 ММ
от 100 кв.м
Толщина, мм | ППС | Минеральная вата
50 | 1912 | 2148
60 | 1948 | 2222
80 | 2020 | 2370
100 | 2092 | 2518
120 | 2164 | 2667
150 | 2272 | 2889
180 | 2380 | 3048
200 | 2452 | 3260
250 | 2632 | 3630

КРОВЕЛЬНЫЕ СЭНДВИЧ-ПАНЕЛИ ШИРИНОЙ 1000 ММ
от 100 кв.м
Толщина, мм | ППС | Минеральная вата
60 | 2073 | 2346
80 | 2145 | 2494
100 | 2217 | 2643
120 | 2289 | 2791
150 | 2397 | 3013
180 | 2505 | 3236
200 | 2577 | 3384
250 | 2757 | 3754
"""


def _seed_steelpanel_prices(db: Session, supplier_id: int) -> None:
    """
    Простейший парсер текста прайса SteelPanel.
    В реальной системе сюда можно подать текст, извлечённый из PDF.
    """
    current_section: str | None = None
    width_mm_map = {
        "wall_1190": 1190,
        "wall_1000": 1000,
        "roof_1000": 1000,
    }

    for raw_line in STEELPANEL_PRICE_TEXT.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        upper = line.upper()
        if "СТЕНОВЫЕ" in upper and "1190" in upper:
            current_section = "wall_1190"
            continue
        if "СТЕНОВЫЕ" in upper and "1000" in upper and "1190" not in upper:
            current_section = "wall_1000"
            continue
        if "КРОВЕЛЬНЫЕ" in upper and "1000" in upper:
            current_section = "roof_1000"
            continue

        # Пропускаем заголовки таблиц
        if "Толщина" in upper or "ППС" in upper or "МИНЕРАЛЬНАЯ" in upper:
            continue

        # Ожидаем строки вида: "150 | 2242 | 2859"
        parts = [p.strip() for p in line.split("|")]
        if not current_section or len(parts) != 3:
            continue

        try:
            thickness = int(parts[0])
            price_pps = float(parts[1].replace(" ", ""))
            price_mw = float(parts[2].replace(" ", ""))
        except ValueError:
            continue

        width_mm = width_mm_map.get(current_section, 1000)

        # ППС
        db.add(
            SupplierPrice(
                supplier_id=supplier_id,
                panel_type=current_section,
                thickness_mm=thickness,
                insulation="ППС",
                width_mm=width_mm,
                price_rub_m2=price_pps,
                min_order_m2=100.0,
            )
        )
        # Минеральная вата
        db.add(
            SupplierPrice(
                supplier_id=supplier_id,
                panel_type=current_section,
                thickness_mm=thickness,
                insulation="минвата",
                width_mm=width_mm,
                price_rub_m2=price_mw,
                min_order_m2=100.0,
            )
        )



