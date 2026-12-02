"""Параметры PostgreSQL для дополнительного режима запуска."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# Не требуем python-dotenv: вручную читаем простой локальный .env.
# Никогда не загружаем его в GitHub.
file_path = PROJECT_ROOT / '.env'
if file_path.is_file():
    for raw_line in file_path.read_text(encoding='utf-8').splitlines():
        line = raw_line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=',1)
            os.environ.setdefault(key.strip(),value.strip().strip('"').strip("'"))


def connection_settings():
    return {
        'host': os.getenv('DB_HOST','127.0.0.1'),
        'port': int(os.getenv('DB_PORT','5432')),
        'dbname': os.getenv('DB_NAME','chudo_obuv'),
        'user': os.getenv('DB_USER','postgres'),
        'password': os.getenv('DB_PASSWORD',''),
        'connect_timeout':5,
    }
