import os
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]

class Config:
    def __init__(self, host, port, dbname, auth_user, auth_password):
        self.host = host
        self.port = port
        self.dbname = dbname
        self.auth_user = auth_user
        self.auth_password = auth_password

    @staticmethod
    def load():
        load_dotenv(ROOT / ".env")
        host = os.getenv("DB_HOST", "127.0.0.1")
        if host not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Для программы укажи локальный сервер PostgreSQL")
        password = os.getenv("DB_AUTH_PASSWORD", "")
        if not password or password.startswith("CHANGE_ME"):
            raise ValueError("Укажи служебный пароль в .env")
        return Config(host, int(os.getenv("DB_PORT", "5432")),
                      os.getenv("DB_NAME", "cinema"), os.getenv("DB_AUTH_USER", "cinema_auth"),
                      password)