import re
import io
import os
import telebot
import requests
import base64
from urllib.parse import unquote, urlparse
from collections import OrderedDict

# Небольшой загрузчик .env без внешних зависимостей.
def load_env_file(path: str = ".env"):
    if not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip("'").strip('"')
                if key and key not in os.environ:
                    os.environ[key] = value
    except OSError:
        pass

load_env_file()

# --- НАСТРОЙКИ ---
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
FILE_URL = os.getenv("FILE_URL", "")
# Отдельные опции вывода (можно включить любые комбинации):
SEND_CODE_BLOCKS = True   # блоки кода в сообщениях (по странам)
SEND_FILES = True        # файлы по странам (все в одном сообщении)
# -----------------

if not BOT_TOKEN:
    raise ValueError("Не задан BOT_TOKEN. Добавьте его в .env файл.")
if not FILE_URL:
    raise ValueError("Не задан FILE_URL. Добавьте его в .env файл.")

bot = telebot.TeleBot(BOT_TOKEN)

# Код страны (2 буквы ISO) -> флаг-эмодзи (Regional Indicator)
def country_code_to_flag(code):
    if not code or len(code) != 2 or not code.isalpha():
        return "🌐"
    return "".join(chr(ord(c) + 127397) for c in code.upper())

# Извлечь страну из vless-ссылки (фрагмент после # или имя хоста). Возвращает эмодзи флага или текст.
def get_country_from_vless(link):
    if not link or "vless://" not in link:
        return "🌐"
    try:
        parsed = urlparse(link)
        fragment = unquote(parsed.fragment or "")
        if fragment:
            # Часто: "DE - Frankfurt", "US", "NL Amsterdam"
            first = re.split(r"[\s\-–—|]+", fragment.strip())[0]
            if len(first) == 2 and first.isalpha():
                return country_code_to_flag(first)
            # Название страны по-английски -> код
            names = {
                "germany": "DE", "usa": "US", "united": "US", "netherlands": "NL",
                "france": "FR", "uk": "GB", "britain": "GB", "singapore": "SG",
                "japan": "JP", "canada": "CA", "australia": "AU", "italy": "IT",
                "spain": "ES", "poland": "PL", "turkey": "TR", "india": "IN",
                "brazil": "BR", "korea": "KR", "sweden": "SE", "switzerland": "CH",
                "finland": "FI", "norway": "NO", "austria": "AT", "belgium": "BE",
                "ireland": "IE", "portugal": "PT", "romania": "RO", "ukraine": "UA",
                "czech": "CZ", "hungary": "HU", "greece": "GR", "israel": "IL",
                "russia": "RU", "china": "CN", "hong": "HK", "taiwan": "TW",
                "thailand": "TH", "vietnam": "VN", "indonesia": "ID", "malaysia": "MY",
                "philippines": "PH", "mexico": "MX", "argentina": "AR", "chile": "CL",
                "colombia": "CO", "south": "ZA", "egypt": "EG", "uae": "AE", "dubai": "AE",
            }
            key = first.lower()[:15]
            for name, code in names.items():
                if name in key or key in name:
                    return country_code_to_flag(code)
            # Нет эмодзи — показываем текст (первое слово из фрагмента)
            return first[:25] if len(first) <= 25 else first[:22] + "..."
        host = (parsed.netloc or "").split("@")[-1].split(":")[0]
        if host:
            part = host.split(".")[0]
            if len(part) == 2 and part.isalpha():
                return country_code_to_flag(part)
            # Не код — показываем текст хоста
            return part[:25] if len(part) <= 25 else part[:22] + "..."
    except Exception:
        pass
    return "🌐"

def decode_base64_lines(encoded_text):
    """
    Декодирует многострочный текст из Base64.
    Возвращает строку с декодированными данными или сообщение об ошибке.
    """
    decoded_lines = []
    # Разделяем текст на отдельные строки
    lines = encoded_text.strip().split('\n')

    for i, line in enumerate(lines):
        line = line.strip() # Убираем лишние пробелы
        if not line: # Пропускаем пустые строки
            continue
        try:
            # Декодируем строку из Base64
            # Добавляем недостающий padding '=', если нужно (иногда его опускают)
            padded_line = line
            missing_padding = len(line) % 4
            if missing_padding:
                padded_line += '=' * (4 - missing_padding)

            decoded_bytes = base64.b64decode(padded_line)
            decoded_string = decoded_bytes.decode('utf-8')
            decoded_lines.append(decoded_string)
        except Exception as e:
            error_msg = f"Ошибка декодирования строки {i+1}: {e}"
            print(error_msg) # Логируем ошибку в консоль
            decoded_lines.append(f"// {error_msg}") # Добавляем комментарий в результат

    return '\n'.join(decoded_lines)

def fetch_and_decode_vpn_links():
    """
    Скачивает файл по URL и декодирует его содержимое из Base64.
    Возвращает декодированный текст или None в случае ошибки.
    """
    try:
        print(f"Загрузка файла с {FILE_URL}...")
        response = requests.get(FILE_URL, timeout=15)
        response.raise_for_status()  # Проверим, успешен ли запрос

        # Предполагаем, что файл в кодировке UTF-8
        response.encoding = 'utf-8'
        encoded_content = response.text
        print(f"Файл загружен. Размер: {len(encoded_content)} символов.")

        if not encoded_content:
            return "Файл пуст."

        print("Декодирование Base64...")
        decoded_text = decode_base64_lines(encoded_content)
        print("Декодирование завершено.")
        return decoded_text

    except requests.exceptions.RequestException as e:
        error_message = f"Ошибка при загрузке файла: {e}"
        print(error_message)
        return None
    except Exception as e:
        error_message = f"Неожиданная ошибка: {e}"
        print(error_message)
        return None

def _fetch_and_group(message):
    """Загружает ссылки, группирует по странам. Возвращает (msg, sorted_groups) или (msg, None) при ошибке."""
    msg = bot.send_message(message.chat.id, "🔄 Загружаю и декодирую ссылки, подождите...")
    decoded = fetch_and_decode_vpn_links()
    if decoded is None:
        bot.edit_message_text("❌ Не удалось загрузить или обработать файл. Попробуйте позже.", message.chat.id, msg.message_id)
        return msg, None
    if not decoded.strip():
        bot.edit_message_text("✅ Файл успешно обработан, но он оказался пустым.", message.chat.id, msg.message_id)
        return msg, None
    lines = [line.strip() for line in decoded.split('\n') if line.strip()]
    groups = OrderedDict()
    for link in lines:
        label = get_country_from_vless(link) if link.startswith("vless://") else "🌐"
        groups.setdefault(label, []).append(link)
    sorted_groups = dict(sorted(groups.items(), key=lambda x: (-len(x[1]), str(x[0]))))
    return msg, sorted_groups

def _send_as_messages(msg, message, sorted_groups):
    """Отправляет ссылки блоками кода в сообщениях по странам."""
    message_blocks = []
    for label, links in sorted_groups.items():
        header = f"**{label}** — {len(links)} серверов\n\n"
        part_blocks = [f"```\n{link}\n```" for link in links]
        message_blocks.append((header, part_blocks))
    max_total = 4096
    prefix_first = "✅ Ссылки по странам:\n\n"
    prefix_next = "📄 Продолжение:\n\n"
    max_body = max_total - len(prefix_next)

    def parts_to_text(parts):
        return "\n\n".join(h + "\n\n".join(p) for h, p in parts)

    expanded_blocks = []
    for header, part_blocks in message_blocks:
        section_max = max_body - len(header) - 4
        chunk, chunk_len = [], 0
        for blk in part_blocks:
            add_len = len(blk) + (2 if chunk else 0)
            if chunk and chunk_len + add_len > section_max:
                expanded_blocks.append((header, chunk))
                chunk, chunk_len = [blk], len(blk)
                header = re.sub(r' — \d+ серверов\s*$', ' — продолжение\n\n', header)
            else:
                chunk.append(blk)
                chunk_len += add_len
        if chunk:
            expanded_blocks.append((header, chunk))

    messages_to_send = []
    current_parts = []
    for header, part_blocks in expanded_blocks:
        try_add = current_parts + [(header, part_blocks)]
        prefix_used = prefix_first if not messages_to_send else prefix_next
        if current_parts and len(prefix_used) + len(parts_to_text(try_add)) > max_total:
            messages_to_send.append((prefix_used, current_parts))
            current_parts = [(header, part_blocks)]
        else:
            current_parts = try_add
    if current_parts:
        messages_to_send.append((prefix_first if not messages_to_send else prefix_next, current_parts))

    def send_chunk(prefix, parts, is_first):
        t = prefix + parts_to_text(parts)
        if len(t) > max_total:
            max_content = max_total - len(prefix_next) - 4
            acc, acc_len = [], len(prefix)
            for h, p in parts:
                raw = h + "\n\n".join(p)
                add_len = len(raw) + 2
                if len(raw) > max_content and p:
                    p = [p[0][:max_content - 20] + "\n...(обрезано)"]
                    raw = h + "\n\n".join(p)
                    add_len = len(raw) + 2
                if acc and acc_len + add_len > max_total:
                    send_chunk(prefix_next, acc, False)
                    acc, acc_len = [(h, p)], len(prefix_next) + add_len
                else:
                    acc.append((h, p))
                    acc_len = (len(prefix) + add_len) if len(acc) == 1 else acc_len + add_len
            if acc:
                send_chunk(prefix_next if len(parts) > 1 else prefix, acc, False)
            return
        if is_first:
            bot.edit_message_text(t, message.chat.id, msg.message_id, parse_mode='Markdown')
        else:
            bot.send_message(message.chat.id, t, parse_mode='Markdown')

    for i, (prefix_text, parts) in enumerate(messages_to_send):
        send_chunk(prefix_text, parts, i == 0)

def _send_as_files(chat_id, sorted_groups):
    """Отправляет файлы по странам (media group, до 10 в одном сообщении)."""
    from telebot import types
    MEDIA_GROUP_SIZE = 10
    all_media = []
    for label, links in sorted_groups.items():
        all_media.append(types.InputMediaDocument(
            media="\n".join(links).encode('utf-8'),
            caption=f"{label} — {len(links)} серверов"
        ))
    if all_media:
        bot.send_message(chat_id, "📁 Файлы по странам (все в одном сообщении):")
    for i in range(0, len(all_media), MEDIA_GROUP_SIZE):
        batch = all_media[i:i + MEDIA_GROUP_SIZE]
        try:
            bot.send_media_group(chat_id, batch)
        except Exception:
            items = list(sorted_groups.items())
            for j, m in enumerate(batch):
                if i + j < len(items):
                    label, links = items[i + j]
                    safe_name = (re.sub(r'[^\w\s\-—.]', '', label).strip() or "Other")[:30]
                    try:
                        bot.send_document(chat_id, io.BytesIO(m.media), visible_file_name=f"{safe_name} — {len(links)}.txt", caption=m.caption)
                    except Exception:
                        pass

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    """Отправляет приветственное сообщение и инструкцию."""
    welcome_text = (
        "👋 Привет! Я бот для получения VPN-ссылок.\n\n"
        "Команды:\n"
        "• /get_vpn — по настройкам (блоки кода, файлы)\n"
        "• /get_in_messages — только блоки кода в сообщениях\n"
        "• /get_in_file — только файлы по странам (одним сообщением)\n\n"
        f"Источник: {FILE_URL}"
    )
    bot.reply_to(message, welcome_text)

@bot.message_handler(commands=['get_in_messages'])
def cmd_get_in_messages(message):
    """Только блоки кода в сообщениях."""
    msg, sorted_groups = _fetch_and_group(message)
    if sorted_groups is None:
        return
    _send_as_messages(msg, message, sorted_groups)

@bot.message_handler(commands=['get_in_file'])
def cmd_get_in_file(message):
    """Только файлы по странам (одним сообщением)."""
    msg, sorted_groups = _fetch_and_group(message)
    if sorted_groups is None:
        return
    bot.edit_message_text("✅ Обработка завершена.", message.chat.id, msg.message_id)
    _send_as_files(message.chat.id, sorted_groups)

@bot.message_handler(commands=['get_vpn'])
def send_vpn_links(message):
    """Обрабатывает команду /get_vpn: по настройкам отправляет блоки кода и/или файлы."""
    msg, sorted_groups = _fetch_and_group(message)
    if sorted_groups is None:
        return
    if SEND_CODE_BLOCKS:
        _send_as_messages(msg, message, sorted_groups)
    else:
        if not SEND_FILES:
            bot.edit_message_text("✅ Ни один вид вывода не включён. Включите в настройках: SEND_CODE_BLOCKS или SEND_FILES.", message.chat.id, msg.message_id)
        else:
            bot.edit_message_text("✅ Обработка завершена.", message.chat.id, msg.message_id)
    if SEND_FILES:
        _send_as_files(message.chat.id, sorted_groups)

# Запуск бота
if __name__ == '__main__':
    print("Бот запущен...")
    bot.infinity_polling()