# Инструкция по созданию репозитория на GitHub

## Способ 1: GitHub Desktop (Самый простой) ⭐ РЕКОМЕНДУЕТСЯ

1. **Скачайте GitHub Desktop:**
   - Перейдите на https://desktop.github.com/
   - Скачайте и установите GitHub Desktop
   - Войдите в свой аккаунт GitHub

2. **Добавьте локальный репозиторий:**
   - Откройте GitHub Desktop
   - File → Add Local Repository
   - Нажмите "Choose..." и выберите папку: `C:\Users\user\Desktop\b2b агент`
   - Нажмите "Add repository"

3. **Опубликуйте на GitHub:**
   - В GitHub Desktop нажмите "Publish repository"
   - Выберите имя репозитория (например: `b2b-agent`)
   - Выберите, сделать ли репозиторий публичным или приватным
   - Нажмите "Publish repository"

Готово! Ваш код теперь на GitHub.

---

## Способ 2: Установить Git и использовать командную строку

1. **Установите Git:**
   - Скачайте с https://git-scm.com/download/win
   - Установите с настройками по умолчанию
   - Перезапустите командную строку

2. **Выполните команды:**
   ```bash
   cd "C:\Users\user\Desktop\b2b агент"
   git init
   git add .
   git commit -m "Initial commit: B2B агент для продажи стройматериалов"
   ```

3. **Создайте репозиторий на GitHub:**
   - Зайдите на https://github.com
   - Нажмите "+" → "New repository"
   - Имя: `b2b-agent` (или любое другое)
   - НЕ добавляйте README, .gitignore, лицензию (они уже есть)
   - Нажмите "Create repository"

4. **Подключите и загрузите:**
   ```bash
   git remote add origin https://github.com/ВАШ_USERNAME/b2b-agent.git
   git branch -M main
   git push -u origin main
   ```

---

## Способ 3: Загрузка через веб-интерфейс GitHub

1. **Создайте репозиторий на GitHub:**
   - Зайдите на https://github.com
   - Нажмите "+" → "New repository"
   - Имя: `b2b-agent`
   - НЕ добавляйте README, .gitignore, лицензию
   - Нажмите "Create repository"

2. **Загрузите файлы:**
   - На странице нового репозитория нажмите "uploading an existing file"
   - Перетащите ВСЕ файлы из папки `C:\Users\user\Desktop\b2b агент`
   - НЕ загружайте:
     - `b2b_agent.db` (база данных)
     - `__pycache__` (папка с кэшем Python)
   - Нажмите "Commit changes"

---

## Рекомендация

**Используйте GitHub Desktop** - это самый простой способ для начинающих. Он автоматически:
- Инициализирует git репозиторий
- Создаст первый коммит
- Опубликует на GitHub
- Настроит синхронизацию

После установки GitHub Desktop просто откройте папку проекта и нажмите "Publish repository"!

