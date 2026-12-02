"""Запуск: python main.py. По умолчанию автономная база SQLite."""
import os
from src.ui import ShoeApp


def main():
    if os.getenv('DB_BACKEND', 'sqlite').lower() == 'postgres':
        from src.repository import ShoeRepository
        repository = ShoeRepository()
    else:
        from src.sqlite_repository import SQLiteShoeRepository
        repository = SQLiteShoeRepository()
    app = ShoeApp(repository)
    app.mainloop()


if __name__ == '__main__':
    main()
