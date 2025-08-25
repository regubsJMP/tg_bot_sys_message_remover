# Telegram Group System Messages Cleaner (Cloud Run)

Бот удаляет **системные сообщения** в группах (join/leave, pinned, смена названия/фото) и **никогда** не трогает обычные сообщения участников. После удаления — отправляет владельцу (OWNER) уведомление в личку.

## Требования

- Аккаунт GCP с включённым Cloud Run
- Репозиторий GitHub, подключенный к Cloud Build/Cloud Run (или деплой через `gcloud`)
- **BotFather**:
  - Включить **Privacy Mode = ENABLED** (`/setprivacy`)
  - Сделать бота **администратором** в нужных группах с правом **Delete messages**
- Переменные окружения:
  - `BOT_TOKEN` — токен бота
  - `GROUP_OWNER_ID` — Telegram user_id владельца (числом)
  - `WEBHOOK_SECRET_TOKEN` — любой строковый секрет (не обязателен, но желательно)

## Развёртывание (вариант A: Cloud Run из GitHub)

1. Залейте этот репозиторий на GitHub.
2. В GCP → Cloud Run → Create service → Deploy one revision from a source → GitHub.
3. Укажите репозиторий/ветку.
4. Установите переменные окружения:
   - `BOT_TOKEN=...`
   - `GROUP_OWNER_ID=123456789`
   - `WEBHOOK_SECRET_TOKEN=your-long-random-secret`
5. После первого успешного билда/деплоя у вас будет URL Cloud Run вида:
   ```
   https://<service>-<hash>-<region>.a.run.app
   ```

6. **Настройте Webhook**:
   ```bash
   curl -X POST "https://api.telegram.org/bot$BOT_TOKEN/setWebhook"      -d "url=https://<your-cloud-run-url>/webhook"      -d 'allowed_updates=["message","chat_member","my_chat_member"]'      -d "drop_pending_updates=true"      -d "secret_token=$WEBHOOK_SECRET_TOKEN"
   ```

   > Обратите внимание: `secret_token` должен совпадать с `WEBHOOK_SECRET_TOKEN` — тогда каждый запрос Telegram к вебхуку будет подписан заголовком `X-Telegram-Bot-Api-Secret-Token`, и ваше приложение его проверит.

7. Проверка:
   - `GET https://<your-cloud-run-url>/` → `OK`
   - `GET https://<your-cloud-run-url>/healthz` → `healthy`

## Развёртывание (вариант B: через Docker образ)

```bash
gcloud builds submit --tag gcr.io/<PROJECT_ID>/tg-cleaner
gcloud run deploy tg-cleaner   --image gcr.io/<PROJECT_ID>/tg-cleaner   --platform managed   --region <REGION>   --allow-unauthenticated   --set-env-vars BOT_TOKEN=XXXXX,GROUP_OWNER_ID=123456789,WEBHOOK_SECRET_TOKEN=your-secret
```

Затем так же `setWebhook`, как выше.

## Почему бот не удаляет обычные сообщения?

- Включён **Privacy Mode**. В группах Телеграм не доставляет боту обычные сообщения пользователей (кроме команд/упоминаний/ответов), но **системные события** приходят всегда.
- В коде мы удаляем **только** сообщения, которые содержат поля:
  - `new_chat_members`, `left_chat_member`, `pinned_message`,
  - `new_chat_title`, `new_chat_photo`, `delete_chat_photo`.

## Безопасность

- Секрет вебхука (`WEBHOOK_SECRET_TOKEN`) проверяется по заголовку `X-Telegram-Bot-Api-Secret-Token`.
- Бот обрабатывает только чаты типов `group`/`supergroup`.
- Ошибки удаления/отправки владельцу логируются, чтобы бот не падал.

## Права бота в группе

- Сделайте бота администратором и выдать **Delete messages**.
- Иначе удаление системных сообщений будет падать с ошибкой недостатка прав.

## Обновление `allowed_updates`

Боту хватает:
```json
["message","chat_member","my_chat_member"]
```
Не включайте лишние типы, если они не нужны.
