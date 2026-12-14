from getpass import getpass
import os
import psycopg
from dotenv import load_dotenv
import bcrypt
from .errors import CinemaError


def hash_password(password):
    raw = password.encode("utf-8")
    if not 8 <= len(raw) <= 72:
        raise CinemaError("Пароль должен содержать от 8 до 72 байт UTF-8")
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password, saved_hash):
    raw = password.encode("utf-8")
    if not 1 <= len(raw) <= 72:
        return False
    try:
        return bcrypt.checkpw(raw, saved_hash.encode("ascii"))
    except (ValueError, UnicodeError):
        return False

USERS = [
    ("admin", "Admin2026", "Администратор", "cinema_user_admin"),
    ("cashier", "Kassir2026", "Кассир", "cinema_user_cashier"),
]

def create_users(conn):
    for login, password, role, db_login in USERS:
        exists = conn.execute(
            "SELECT user_id FROM cinema.users WHERE login = %s", (login,)
        ).fetchone()
        password_hash = hash_password(password)
        conn.execute(
            "INSERT INTO cinema.users (login, password_hash, role_id, db_login, is_active) "
            "VALUES (%s, %s, (SELECT role_id FROM cinema.roles WHERE name = %s), %s, true) "
            "ON CONFLICT (login) DO UPDATE SET "
            "password_hash = EXCLUDED.password_hash, role_id = EXCLUDED.role_id, "
            "db_login = EXCLUDED.db_login, is_active = true",
            (login, password_hash, role, db_login),
        )
        conn.execute(
            "INSERT INTO cinema.audit_log (user_login, action, result, details) "
            "VALUES (current_user, %s, 'SUCCESS', %s)",
            ('USER_UPDATE' if exists else 'USER_CREATE', login),
        )

def main():
    from .config import ROOT
    load_dotenv(ROOT / '.env')
    admin_password = getpass('Пароль postgres: ')
    with psycopg.connect(
        host=os.getenv('DB_HOST', '127.0.0.1'),
        port=int(os.getenv('DB_PORT', '5432')),
        dbname=os.getenv('DB_NAME', 'cinema'),
        user='postgres',
        password=admin_password,
    ) as conn:
        create_users(conn)
    print('Пользователи созданы. Пароли: admin / Admin2026, cashier / Kassir2026.')

if __name__ == '__main__':
    main()
