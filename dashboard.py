from __future__ import annotations

from fastapi import FastAPI, Form, Query
from fastapi.responses import HTMLResponse, JSONResponse

from db import init_db
from orchestrator import plan_and_execute
from tools import generate_proposal, search_catalog

app = FastAPI(title="B2B Стройматериалы – агент")


HTML_PAGE = """
<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8" />
  <title>B2B агент – стройматериалы</title>
  <style>
    body { font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
           margin: 0; padding: 0; background:#0f172a; color:#e5e7eb; }
    .wrapper { max-width: 960px; margin: 0 auto; padding: 32px 16px 64px; }
    .card { background:#020617; border-radius:16px; padding:24px 24px 32px;
            box-shadow:0 20px 40px rgba(15,23,42,0.6); border:1px solid #1f2937; }
    h1 { font-size: 26px; margin-bottom: 8px; color:#f9fafb; }
    .subtitle { color:#9ca3af; font-size:14px; margin-bottom:24px; }
    textarea { width:100%; min-height:120px; border-radius:12px; border:1px solid #374151;
               background:#020617; color:#e5e7eb; padding:12px 14px; resize:vertical;
               font-family: inherit; font-size:14px; }
    textarea:focus { outline:2px solid #2563eb; outline-offset:1px; border-color:#2563eb; }
    button { margin-top:16px; background:linear-gradient(135deg,#1d4ed8,#22c55e);
             border:none; color:white; padding:10px 18px; border-radius:999px;
             font-size:14px; cursor:pointer; font-weight:500; }
    button:hover { opacity:0.95; }
    .section-title { font-size:14px; text-transform:uppercase; letter-spacing:0.08em;
                     color:#6b7280; margin:28px 0 8px; }
    .proposal { white-space:pre-wrap; background:#020617; border-radius:12px;
                border:1px solid #1f2937; padding:14px 16px; font-size:14px; color:#e5e7eb; }
    .hint { font-size:12px; color:#9ca3af; margin-top:6px; }
    .grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(180px,1fr)); gap:12px 16px; }
    .field { display:flex; flex-direction:column; gap:4px; }
    label { font-size:13px; color:#d1d5db; }
    input, select { border-radius:10px; border:1px solid #374151; background:#020617;
                    color:#e5e7eb; padding:8px 10px; font-size:13px; }
    input:focus, select:focus { outline:2px solid #2563eb; outline-offset:1px; border-color:#2563eb; }
    .row { margin-top:12px; }
    .radio-group { display:flex; flex-direction:column; gap:4px; font-size:13px; color:#d1d5db; }
    .radio-group label { font-weight:400; }
    .search-box { display:flex; gap:8px; margin-bottom:24px; }
    .search-box input { flex:1; }
    .search-box button { margin-top:0; }
    .search-results { margin-top:20px; }
    .search-item { background:#1f2937; border-radius:8px; padding:12px; margin-bottom:8px; border:1px solid #374151; }
    .search-item h4 { margin:0 0 6px 0; color:#f9fafb; font-size:14px; }
    .search-item p { margin:4px 0; color:#d1d5db; font-size:12px; }
    .search-stats { color:#9ca3af; font-size:12px; margin-bottom:12px; }
    .price-item { display:grid; grid-template-columns: auto 1fr auto 1fr auto 1fr; gap:8px 12px; align-items:center; margin-top:8px; }
    .price-label { color:#9ca3af; font-size:11px; }
    .price-value { color:#22c55e; font-weight:600; font-size:14px; }
  </style>
</head>
<body>
  <div class="wrapper">
    <div class="card">
      <h1>B2B агент по продаже стройматериалов</h1>
      <div class="subtitle">
        Структурированная форма исключает ошибки в вводе: выберите тип панели, толщину, размеры и площадь.
      </div>

      <div class="section-title">Поиск по базе данных</div>
      <div class="search-box">
        <input type="text" id="search-input" placeholder="Например: сэндвич, SteelPanel, 150, минвата..." />
        <button type="button" id="search-button" onclick="performSearch()">Найти</button>
      </div>
      <div id="search-results" class="search-results"></div>

      <hr style="border:none; border-top:1px solid #374151; margin:32px 0;" />

      <form method="post">
        <div class="section-title">Параметры панели</div>
        <div class="grid">
          <div class="field">
            <label for="panel_type">Тип панели</label>
            <select id="panel_type" name="panel_type" required>
              <option value="roof" {% if panel_type == 'roof' %}selected{% endif %}>Кровельная</option>
              <option value="wall" {% if panel_type == 'wall' %}selected{% endif %}>Стеновая</option>
            </select>
          </div>
          <div class="field">
            <label for="insulation">Утеплитель</label>
            <select id="insulation" name="insulation" required>
              <option value="mineral" {% if insulation == 'mineral' %}selected{% endif %}>Минвата</option>
              <option value="pps" {% if insulation == 'pps' %}selected{% endif %}>Пенополистирол (ППС)</option>
            </select>
          </div>
          <div class="field">
            <label for="thickness_mm">Толщина, мм</label>
            <input id="thickness_mm" name="thickness_mm" type="number" min="40" step="10" value="{{ thickness_mm }}" required />
          </div>
          <div class="field">
            <label for="width_mm">Ширина панели, мм</label>
            <input id="width_mm" name="width_mm" type="number" min="800" step="10" value="{{ width_mm }}" required />
          </div>
          <div class="field">
            <label for="length_mm">Длина панели, мм</label>
            <input id="length_mm" name="length_mm" type="number" min="1000" step="10" value="{{ length_mm }}" required />
          </div>
          <div class="field">
            <label for="qty">Количество панелей, шт</label>
            <input id="qty" name="qty" type="number" min="1" step="1" value="{{ qty }}" required />
          </div>
          <div class="field">
            <label for="total_area_m2">Или общая площадь заказа, м² (опционально)</label>
            <input id="total_area_m2" name="total_area_m2" type="number" min="1" step="0.1" value="{{ total_area_m2 }}" />
          </div>
        </div>

        <div class="row">
          <div class="radio-group">
            <span>Режим расчёта</span>
            <label>
              <input type="radio" name="calc_mode" value="geometry" checked />
              Считать по размерам панелей (длина × ширина × количество)
            </label>
            <label>
              <input type="radio" name="calc_mode" value="area" />
              Считать по общей площади (м²), игнорируя длину/ширину
            </label>
          </div>
        </div>

        <div class="row grid">
          <div class="field">
            <label for="region">Регион доставки</label>
            <input id="region" name="region" type="text" placeholder="Например: Калининград" value="{{ region }}" />
          </div>
          <div class="field">
            <label for="color">Цвет (RAL)</label>
            <input id="color" name="color" type="text" placeholder="Например: RAL 7024 (графит)" value="{{ color }}" />
          </div>
        </div>

        <button type="submit">Рассчитать коммерческое предложение</button>
      </form>

      {% if proposal %}
      <div class="section-title">Итоговое КП</div>
      <div class="proposal">{{ proposal }}</div>
      {% endif %}
    </div>
  </div>
  <script>
    // Делаем функцию глобальной
    function performSearch() {
      console.log('performSearch called');
      const searchInput = document.getElementById('search-input');
      if (!searchInput) {
        console.error('search-input element not found');
        alert('Ошибка: поле поиска не найдено');
        return;
      }
      
      const query = searchInput.value.trim();
      console.log('Search query:', query);
      
      if (!query) {
        alert('Введите запрос для поиска');
        return;
      }
      
      const resultsDiv = document.getElementById('search-results');
      if (!resultsDiv) {
        console.error('search-results element not found');
        alert('Ошибка: контейнер результатов не найден');
        return;
      }
      
      resultsDiv.innerHTML = '<div style="color:#9ca3af;">Поиск...</div>';
      
      console.log('Fetching:', `/api/search?q=${encodeURIComponent(query)}`);
      fetch(`/api/search?q=${encodeURIComponent(query)}`)
        .then(response => {
          console.log('Response status:', response.status);
          if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
          }
          return response.json();
        })
        .then(data => {
          console.log('Search result:', data);
          let html = '';
          
          if (data.suppliers_count === 0 && data.prices_count === 0) {
            html = '<div class="search-stats">Ничего не найдено по запросу: "' + query + '"</div>';
          } else {
            html = '<div class="search-stats">Найдено: ' + data.suppliers_count + ' поставщиков, ' + data.prices_count + ' позиций в прайсе</div>';
            
            if (data.suppliers.length > 0) {
              html += '<div class="section-title" style="margin-top:16px;">Поставщики</div>';
              data.suppliers.forEach(s => {
                html += '<div class="search-item" style="position:relative;">';
                html += '<h4>' + s.name + '</h4>';
                html += '<p><strong>Специализация:</strong> ' + s.specialization + '</p>';
                html += '<p><strong>Регион:</strong> ' + s.region + '</p>';
                html += '<p><strong>Контакты:</strong> ' + s.contact_api + '</p>';
                html += '<p><strong>Рейтинг:</strong> ' + (s.reliability_score * 100).toFixed(0) + '%</p>';
                html += '<button class="delete-supplier-btn" data-supplier-id="' + s.id + '" data-supplier-name="' + s.name.replace(/"/g, '&quot;') + '" style="position:absolute; top:8px; right:8px; background:#ef4444; color:white; border:none; padding:4px 12px; border-radius:4px; cursor:pointer; font-size:12px;">Удалить</button>';
                html += '</div>';
              });
            }
            
            if (data.prices.length > 0) {
              html += '<div class="section-title" style="margin-top:16px;">Прайс</div>';
              data.prices.forEach(p => {
                const panelTypeNames = {
                  'wall_1190': 'Стеновая 1190мм',
                  'wall_1000': 'Стеновая 1000мм',
                  'roof_1000': 'Кровельная 1000мм'
                };
                html += '<div class="search-item" style="position:relative;">';
                html += '<h4>' + (panelTypeNames[p.panel_type] || p.panel_type) + '</h4>';
                html += '<div style="margin-bottom:8px; color:#666; font-size:14px;"><strong>Поставщик:</strong> ' + (p.supplier_name || 'Неизвестный') + '</div>';
                html += '<div class="price-item">';
                html += '<span class="price-label">Толщина:</span><span>' + p.thickness_mm + ' мм</span>';
                html += '<span class="price-label">Утеплитель:</span><span>' + p.insulation + '</span>';
                html += '<span class="price-label">Ширина:</span><span>' + p.width_mm + ' мм</span>';
                html += '<span class="price-label">Цена за м²:</span><span class="price-value">' + p.price_rub_m2.toFixed(0) + ' руб.</span>';
                html += '<span class="price-label">Мин. заказ:</span><span>' + p.min_order_m2 + ' м²</span>';
                html += '</div>';
                html += '<button class="delete-price-btn" data-price-id="' + p.id + '" style="position:absolute; top:8px; right:8px; background:#ef4444; color:white; border:none; padding:4px 12px; border-radius:4px; cursor:pointer; font-size:12px;">Удалить</button>';
                html += '</div>';
              });
            }
          }
          
          resultsDiv.innerHTML = html;
        })
        .catch(error => {
          console.error('Search error:', error);
          const resultsDiv = document.getElementById('search-results');
          if (resultsDiv) {
            resultsDiv.innerHTML = 
              '<div style="color:#ef4444;">Ошибка при поиске: ' + error.message + '</div>';
          } else {
            alert('Ошибка при поиске: ' + error.message);
          }
        });
    }
    
    // Делаем функции доступными глобально (для совместимости)
    window.performSearch = performSearch;
    
    // Функция удаления поставщика
    function deleteSupplier(supplierId, supplierName) {
      var message = 'Вы уверены, что хотите удалить поставщика "' + supplierName + '"?\\n\\nВнимание: все связанные прайсы также будут удалены!';
      if (!confirm(message)) {
        return;
      }
      fetch('/api/suppliers/' + supplierId, {
        method: 'DELETE'
      })
      .then(response => response.json())
      .then(data => {
        if (data.success) {
          alert('Поставщик и все связанные прайсы успешно удалены');
          // Обновляем результаты поиска
          const searchInput = document.getElementById('search-input');
          if (searchInput && searchInput.value) {
            performSearch();
          }
        } else {
          alert('Ошибка при удалении: ' + (data.error || 'Неизвестная ошибка'));
        }
      })
      .catch(error => {
        alert('Ошибка при удалении: ' + error.message);
      });
    }
    
    // Функция удаления прайса
    function deletePrice(priceId) {
      if (!confirm('Вы уверены, что хотите удалить этот прайс?')) {
        return;
      }
      fetch('/api/prices/' + priceId, {
        method: 'DELETE'
      })
      .then(response => response.json())
      .then(data => {
        if (data.success) {
          alert('Прайс успешно удалён');
          // Обновляем результаты поиска
          const searchInput = document.getElementById('search-input');
          if (searchInput && searchInput.value) {
            performSearch();
          }
        } else {
          alert('Ошибка при удалении: ' + (data.error || 'Неизвестная ошибка'));
        }
      })
      .catch(error => {
        alert('Ошибка при удалении: ' + error.message);
      });
    }
    
    // Делаем функции удаления доступными глобально
    window.deleteSupplier = deleteSupplier;
    window.deletePrice = deletePrice;
    
    // Инициализация при загрузке страницы
    document.addEventListener('DOMContentLoaded', function() {
      console.log('DOM loaded');
      
      const searchInput = document.getElementById('search-input');
      const searchButton = document.getElementById('search-button');
      
      // Проверяем, что элементы найдены
      if (!searchInput) {
        console.error('search-input element not found!');
      }
      if (!searchButton) {
        console.error('search-button element not found!');
      }
      
      // Поиск по Enter
      if (searchInput) {
        searchInput.addEventListener('keypress', function(e) {
          if (e.key === 'Enter') {
            console.log('Enter pressed');
            e.preventDefault();
            if (typeof performSearch === 'function') {
              performSearch();
            } else {
              console.error('performSearch is not a function!');
              alert('Ошибка: функция поиска не найдена');
            }
          }
        });
      }
      
      // Обработчик для кнопки поиска (дополнительно к onclick)
      if (searchButton) {
        searchButton.addEventListener('click', function(e) {
          console.log('Search button clicked (addEventListener)');
          e.preventDefault();
          e.stopPropagation();
          if (typeof performSearch === 'function') {
            performSearch();
          } else {
            console.error('performSearch is not a function!');
            alert('Ошибка: функция поиска не найдена');
          }
        });
      }
      
      // Проверяем, что функция доступна
      if (typeof performSearch === 'function') {
        console.log('performSearch function is available');
      } else {
        console.error('performSearch function is NOT available');
        alert('ОШИБКА: функция performSearch не найдена! Проверьте консоль.');
      }
      
      // Тест: пробуем вызвать функцию напрямую
      console.log('Testing performSearch...');
      try {
        if (typeof performSearch === 'function') {
          console.log('performSearch is callable');
        }
      } catch (e) {
        console.error('Error testing performSearch:', e);
      }
      
      // Обработчики для кнопок удаления через делегирование событий
      document.addEventListener('click', function(e) {
        // Удаление поставщика
        if (e.target && e.target.classList.contains('delete-supplier-btn')) {
          const supplierId = parseInt(e.target.getAttribute('data-supplier-id'));
          const supplierName = e.target.getAttribute('data-supplier-name');
          deleteSupplier(supplierId, supplierName);
        }
        // Удаление прайса
        if (e.target && e.target.classList.contains('delete-price-btn')) {
          const priceId = parseInt(e.target.getAttribute('data-price-id'));
          deletePrice(priceId);
        }
      });
    });
  </script>
</body>
</html>
"""


def _render_html(
    panel_type: str = "roof",
    insulation: str = "mineral",
    thickness_mm: str = "",
    width_mm: str = "",
    length_mm: str = "",
    qty: str = "1",
    total_area_m2: str = "",
    region: str = "",
    color: str = "",
    proposal: str | None = None,
) -> HTMLResponse:
    replacements = {
        "{{ panel_type }}": panel_type,
        "{{ insulation }}": insulation,
        "{{ thickness_mm }}": thickness_mm,
        "{{ width_mm }}": width_mm,
        "{{ length_mm }}": length_mm,
        "{{ qty }}": qty,
        "{{ total_area_m2 }}": total_area_m2,
        "{{ region }}": region,
        "{{ color }}": color,
    }
    import html
    page = HTML_PAGE
    for k, v in replacements.items():
        page = page.replace(k, v or "")
    if proposal:
        page = page.replace(
            "{% if proposal %}",
            "",
        ).replace(
            "{% endif %}",
            "",
        ).replace("{{ proposal }}", html.escape(proposal))
    else:
        # убрать блок КП, если его нет
        start = page.find("{% if proposal %}")
        end = page.find("{% endif %}") + len("{% endif %}")
        if start != -1 and end != -1:
            page = page[:start] + "" + page[end:]
        page = page.replace("{{ proposal }}", "")
    return HTMLResponse(content=page)


@app.on_event("startup")
def _on_startup() -> None:
    # Инициализируем БД и сиды при старте сервиса
    init_db(seed_demo=True)


@app.get("/", response_class=HTMLResponse)
def get_form() -> HTMLResponse:
    return _render_html()


@app.get("/api/search")
def api_search(q: str = Query(..., description="Строка поиска по БД")) -> JSONResponse:
    """
    Простой \"гугл-поиск\" по БД (поставщики + прайс SteelPanel).
    Пример: /api/search?q=сэндвич или /api/search?q=SteelPanel
    """
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    try:
        logger.info("API search called with query: '%s'", q)
        result = search_catalog(q)
        logger.info("API search result: %d suppliers, %d prices", result.get("suppliers_count", 0), result.get("prices_count", 0))
        return JSONResponse(content=result)
    except Exception as e:
        logger.error("Error in api_search: %s", str(e), exc_info=True)
        return JSONResponse(
            content={
                "error": str(e),
                "suppliers_count": 0,
                "prices_count": 0,
                "suppliers": [],
                "prices": [],
                "query": q
            },
            status_code=500
        )


@app.get("/api/debug/db")
def debug_db() -> JSONResponse:
    """Отладочный endpoint для проверки содержимого БД."""
    from db import get_db, Supplier, SupplierPrice
    db = get_db()
    try:
        all_suppliers = db.query(Supplier).all()
        all_prices = db.query(SteelPanelPrice).all()
        return JSONResponse(content={
            "suppliers": [
                {
                    "id": s.id,
                    "name": s.name,
                    "region": s.region,
                    "specialization": s.specialization,
                }
                for s in all_suppliers
            ],
            "prices_count": len(all_prices),
            "suppliers_count": len(all_suppliers),
        })
    finally:
        db.close()


@app.delete("/api/suppliers/{supplier_id}")
def delete_supplier(supplier_id: int) -> JSONResponse:
    """Удаляет поставщика из БД по ID. Также удаляет все связанные прайсы."""
    from db import get_db, Supplier, SupplierPrice
    db = get_db()
    try:
        supplier = db.query(Supplier).filter_by(id=supplier_id).first()
        if not supplier:
            return JSONResponse(
                content={"success": False, "error": "Поставщик не найден"},
                status_code=404
            )
        
        # Удаляем все связанные прайсы
        prices_count = db.query(SupplierPrice).filter_by(supplier_id=supplier_id).count()
        db.query(SupplierPrice).filter_by(supplier_id=supplier_id).delete()
        
        # Удаляем поставщика
        db.delete(supplier)
        db.commit()
        
        return JSONResponse(content={
            "success": True,
            "message": f"Поставщик и {prices_count} связанных прайсов удалены"
        })
    except Exception as e:
        db.rollback()
        import logging
        logger = logging.getLogger(__name__)
        logger.error("Error deleting supplier: %s", str(e))
        return JSONResponse(
            content={"success": False, "error": str(e)},
            status_code=500
        )
    finally:
        db.close()


@app.delete("/api/prices/{price_id}")
def delete_price(price_id: int) -> JSONResponse:
    """Удаляет прайс из БД по ID."""
    from db import get_db, SupplierPrice
    db = get_db()
    try:
        price = db.query(SupplierPrice).filter_by(id=price_id).first()
        if not price:
            return JSONResponse(
                content={"success": False, "error": "Прайс не найден"},
                status_code=404
            )
        
        db.delete(price)
        db.commit()
        return JSONResponse(content={"success": True, "message": "Прайс удалён"})
    except Exception as e:
        db.rollback()
        import logging
        logger = logging.getLogger(__name__)
        logger.error("Error deleting price: %s", str(e))
        return JSONResponse(
            content={"success": False, "error": str(e)},
            status_code=500
        )
    finally:
        db.close()


@app.post("/api/suppliers/{supplier_id}/prices")
def add_supplier_price(
    supplier_id: int,
    panel_type: str | None = Form(None),
    thickness_mm: int | None = Form(None),
    insulation: str | None = Form(None),
    width_mm: int | None = Form(None),
    price_rub_m2: float = Form(...),
    min_order_m2: float | None = Form(None),
) -> JSONResponse:
    """
    Добавляет прайс для поставщика.
    Для сэндвич-панелей: panel_type, thickness_mm, insulation, width_mm обязательны.
    Для других товаров: можно использовать product_name вместо panel_type.
    """
    from db import get_db, Supplier, SupplierPrice
    db = get_db()
    try:
        supplier = db.query(Supplier).filter_by(id=supplier_id).first()
        if not supplier:
            return JSONResponse(
                content={"success": False, "error": "Поставщик не найден"},
                status_code=404
            )
        
        # Создаём новую запись прайса
        new_price = SupplierPrice(
            supplier_id=supplier_id,
            panel_type=panel_type,
            thickness_mm=thickness_mm,
            insulation=insulation,
            width_mm=width_mm,
            price_rub_m2=price_rub_m2,
            min_order_m2=min_order_m2,
        )
        
        db.add(new_price)
        # Обновляем флаг has_price_list у поставщика
        supplier.has_price_list = True
        db.commit()
        
        return JSONResponse(content={
            "success": True,
            "message": "Прайс добавлен",
            "price_id": new_price.id
        })
    except Exception as e:
        db.rollback()
        import logging
        logger = logging.getLogger(__name__)
        logger.error("Error adding price: %s", str(e))
        return JSONResponse(
            content={"success": False, "error": str(e)},
            status_code=500
        )
    finally:
        db.close()


@app.post("/", response_class=HTMLResponse)
def post_form(
    panel_type: str = Form(...),
    insulation: str = Form(...),
    thickness_mm: float = Form(...),
    width_mm: float = Form(...),
    length_mm: float = Form(...),
    qty: int = Form(...),
    total_area_m2: float | None = Form(None),
    calc_mode: str = Form("geometry"),
    region: str | None = Form(None),
    color: str | None = Form(None),
) -> HTMLResponse:
    # Структурированный спецификатор заказа
    product_type = (
        "стеновая сэндвич-панель" if panel_type == "wall" else "кровельная сэндвич-панель"
    )
    material = "минвата" if insulation == "mineral" else "пенополистирол"

    # В зависимости от режима расчёта решаем, использовать ли общую площадь
    total_area_value: float | None
    if calc_mode == "area" and total_area_m2 and total_area_m2 > 0:
        total_area_value = total_area_m2
    else:
        total_area_value = None

    spec = {
        "product_type": product_type,
        "material": material,
        "thickness": thickness_mm,
        "dimensions": [
            {"length": int(length_mm), "width": int(width_mm), "qty": qty},
        ],
        "color": color or None,
        "delivery_region": region or None,
        "deadline": "как можно скорее",
        "total_area_m2": total_area_value,
    }

    best_offer = plan_and_execute(spec)
    if best_offer:
        proposal = generate_proposal(spec, best_offer)
    else:
        proposal = "Не удалось сформировать предложение, заявка передана менеджеру."

    return _render_html(
        panel_type=panel_type,
        insulation=insulation,
        thickness_mm=str(thickness_mm),
        width_mm=str(width_mm),
        length_mm=str(length_mm),
        qty=str(qty),
        total_area_m2=str(total_area_m2 or ""),
        region=region or "",
        color=color or "",
        proposal=proposal,
    )



