# Document Service

HTTP-сервис на FastAPI для хранения версионных DOCX-шаблонов и генерации PDF.
У каждой версии свой список переменных; опубликованной может быть только одна
версия шаблона. Загруженные DOCX и созданные PDF хранятся в Docker volume.

## Запуск

1. Скопируйте `.env.example` в `.env` и задайте безопасный `ADMIN_PASSWORD`.
2. Выполните `docker compose up --build`.
3. API будет доступно на `http://localhost:8000`, интерактивная документация —
   на `http://localhost:8000/docs`.

При первом старте контейнер приложения автоматически применяет Alembic-миграции.
Для локальной разработки PostgreSQL доступен на порту `5433`.

## Основной сценарий

Все методы `/templates` защищены HTTP Basic: используйте значения
`ADMIN_USERNAME` и `ADMIN_PASSWORD` из `.env`.

1. `POST /templates` с JSON `{"code":"contract","name":"Contract"}`.
2. `POST /templates/{id}/versions` (multipart поле `file`) — загрузить DOCX.
   В шаблоне допустимы простые переменные, включая вложенные имена, например
   `{{ client.name }}` и `{{ contract.number }}`.
3. `POST /templates/versions/{version_id}/publish`.
4. `POST /documents` с JSON:

   ```json
   {
     "template_code": "contract",
     "variables": {
       "client.name": "ООО Ромашка",
       "contract.number": "42"
     }
   }
   ```

   Если `version` не передан, берётся опубликованная версия. Ответ содержит
   идентификатор, использованную версию и полный `download_url`. Для развёртывания
   за reverse proxy задайте его внешний адрес в `PUBLIC_BASE_URL`.
5. `GET /documents/{id}` возвращает метаданные, а
   `GET /documents/{id}/download` скачивает сохранённый PDF. DOCX любой версии
   доступен через `GET /templates/versions/{version_id}/download` (Basic auth).

## Проверки

Выполните `uv sync --all-groups` и `uv run pytest`. Интеграционный тест проверяет
сценарий: v1 → PDF → v2 с новой переменной → ошибка валидации → новый PDF →
скачивание истории.

## Решения

- FastAPI оставлен по договорённости; он обеспечивает OpenAPI-документацию и
  валидацию запросов.
- PostgreSQL хранит метаданные и версии; частичный уникальный индекс гарантирует
  одну опубликованную версию на шаблон.
- LibreOffice headless формирует PDF в контейнере. Для каждого документа создаются
  уникальные DOCX/PDF-файлы, поэтому история не перезаписывается.
