from . import queries
import psycopg
from psycopg.rows import dict_row
from .config import Config
from .errors import DatabaseError

class Database:
    def __init__(self, config=None):
        self.config = config or Config.load()
        self.session = None
        self.user = None


    def connect(self, username=None, password=None):
        cfg = self.config
        conn = psycopg.connect(host=cfg.host, port=cfg.port, dbname=cfg.dbname,
            user=username or cfg.auth_user,
            password=cfg.auth_password if password is None else password,
            row_factory=dict_row, connect_timeout=5)
        try:
            role = conn.execute(queries.CHECK_DATABASE_ROLE).fetchone()
            if any(role.values()):
                raise DatabaseError()
            return conn
        except (psycopg.Error, DatabaseError):
            conn.close()
            raise


    def check_connection(self):
        try:
            with self.connect() as conn:
                conn.execute(queries.CHECK_CONNECTION)
        except psycopg.Error as error:
            raise DatabaseError() from error
