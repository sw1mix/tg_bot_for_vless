# tg_bot_for_vless

Telegram-бот для загрузки Base64-подписок с VLESS-ссылками, группировки по странам и отправки в чат.

## Быстрый старт

1. Создайте `.env` в корне проекта:

```env
BOT_TOKEN=your_telegram_bot_token
FILE_URL=https://example.com/your_base64_file.txt
```

2. Установите зависимости:

```bash
pip install pyTelegramBotAPI requests
```

3. Запустите бота:

```bash
python vpn_bot.py
```

## Команды бота

- `/start`, `/help` — справка
- `/get_vpn` — вывод по текущим настройкам
- `/get_in_messages` — только сообщения
- `/get_in_file` — только файлы