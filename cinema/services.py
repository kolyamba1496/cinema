from . import queries
from datetime import datetime, timedelta
import psycopg
from .db import Database
from .models import ADMIN
from .security import verify_password
from .validation import positive_int, ticket_price
from .errors import CinemaError, AccessDenied, DatabaseError

class CinemaService(Database):


    def start_operation(self, action, admin=False, write=False):

        if not self.session:
            self.audit("неавторизован", "ACCESS_DENIED", "DENIED")
            raise AccessDenied("Сначала войдите в систему.")
        conn = None
        try:
            conn = self.connect(self.session["db_login"], self.session["password"])
            user = conn.execute(queries.CHECK_USER_ACCESS, (self.session["id"],)).fetchone()
            if not user:
                raise AccessDenied("Недостаточно прав для выполнения операции.")
            if user["login"] != self.session["login"]:
                raise AccessDenied("Недостаточно прав для выполнения операции.")
            if admin and user["role"] != ADMIN:
                raise AccessDenied("Недостаточно прав для выполнения операции.")
            if write:
                conn.execute(queries.LOCK_SALE if action == "TICKETS_SALE" else queries.LOCK_CHANGES)
            return conn
        except (ValueError, psycopg.Error) as error:
            try:
                self.cancel_operation(conn, action, error)
            finally:
                if conn is not None:
                    conn.close()

    def finish_operation(self, conn, action, write):

        if write:
            conn.execute(queries.ADD_SUCCESS_EVENT, (self.session["login"], action, self.session["id"]))
        conn.commit()

    def cancel_operation(self, conn, action, error):

        if conn is not None and not conn.closed:
            try:
                conn.rollback()
            except psycopg.Error:

                pass
        denied = isinstance(error, (AccessDenied, psycopg.errors.InsufficientPrivilege))
        login = self.session["login"] if self.session else "неавторизован"
        try:
            if denied:
                self.audit(login, "ACCESS_DENIED", "DENIED")
            else:
                self.audit(login, action, "FAILED")
        except DatabaseError:

            pass
        if isinstance(error, psycopg.errors.ForeignKeyViolation):
            if action == 'RECORD_DELETE':
                messages = {
                    'sessions_film_id_fkey': 'Нельзя удалить фильм. Он используется в расписании.',
                    'sessions_hall_id_fkey': 'Нельзя удалить зал. Он используется в расписании.',
                    'sales_session_id_fkey': 'Нельзя удалить сеанс. На него уже проданы билеты.'
                }
                message = messages.get(error.diag.constraint_name, 'Нельзя удалить запись. С ней связаны другие данные.')
            else:
                messages = {
                    'sessions_film_id_fkey': 'Выбранный фильм больше не существует.',
                    'sessions_hall_id_fkey': 'Выбранный зал больше не существует.',
                    'sales_session_id_fkey': 'Сеанс удален. Выберите другой сеанс.',
                    'tickets_seat_id_fkey': 'Выбранное место больше не существует.'
                }
                message = messages.get(error.diag.constraint_name, 'Связанная запись не найдена. Обновите данные.')
            raise CinemaError(message) from error
        if isinstance(error, psycopg.errors.UniqueViolation):
            messages = {
                'halls_number_key': 'Зал уже существует',
                'films_title_unique': 'Фильм с таким названием уже есть в каталоге.',
                'tickets_sale_id_seat_id_key': 'Одно и то же место выбрано дважды.'
            }
            raise CinemaError(messages.get(error.diag.constraint_name, 'Такая запись уже существует.')) from error
        if isinstance(error, psycopg.Error):
            raise DatabaseError() from error
        raise error

    def audit(self, login, action, result):
        try:
            with self.connect() as conn:
                conn.execute(queries.ADD_AUDIT_EVENT,
                    (login[:50], action, result, login[:50]))
        except psycopg.Error as error:
            raise DatabaseError() from error


    def login(self, login, password, role):
        self.session = None
        self.user = None
        login = login.strip()
        try:
            with self.connect() as conn:
                user = conn.execute(queries.FIND_USER,
                                    (login,)).fetchone()
            correct = False
            if user:
                password_ok = verify_password(password, user["password_hash"])
                role_ok = user["role"] == role
                correct = password_ok and role_ok and user["is_active"]
            if not correct:
                self.audit(login, "LOGIN_FAILED", "FAILED")
                raise AccessDenied("Неверный логин, пароль или роль.")
            with self.connect(user["db_login"], password):
                pass
            self.audit(login, "LOGIN_SUCCESS", "SUCCESS")
            self.user = {"id": user["id"], "login": user["login"], "role": user["role"]}
            self.session = dict(self.user, db_login=user["db_login"], password=password)
            return self.user
        except psycopg.Error as error:
            try:
                self.audit(login, "LOGIN_FAILED", "FAILED")
            except DatabaseError:
                pass
            raise DatabaseError() from error


    def logout(self):
        user = self.user
        self.session = None
        self.user = None
        if user:
            self.audit(user["login"], "LOGOUT", "SUCCESS")


    def film_options(self):
        conn = self.start_operation('FILM_OPTIONS', admin=True)
        try:
            genres = [row['name'] for row in conn.execute(queries.GET_GENRES)]
            ages = [row['designation'] for row in conn.execute(queries.GET_RATINGS)]
            return genres, ages
        except psycopg.Error as error:
            self.cancel_operation(conn, 'FILM_OPTIONS', error)
        finally:
            conn.close()

    def films(self, search=''):
        conn = self.start_operation('FILMS_VIEW', admin=True, write=False)
        try:
            result = conn.execute(queries.GET_FILMS, (search.strip(),)).fetchall()
            self.finish_operation(conn, 'FILMS_VIEW', False)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'FILMS_VIEW', error)
        finally:
            conn.close()


    def halls(self):
        conn = self.start_operation('HALLS_VIEW', admin=False, write=False)
        try:
            result = conn.execute(queries.GET_HALLS).fetchall()
            self.finish_operation(conn, 'HALLS_VIEW', False)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'HALLS_VIEW', error)
        finally:
            conn.close()


    def sessions(self, hall_id=None, future=False):
        conn = self.start_operation('SESSIONS_VIEW', admin=False, write=False)
        try:
            query = queries.GET_SESSIONS
            if future:
                query += ' AND s.start_time>LOCALTIMESTAMP'
            result = conn.execute(query + ' ORDER BY s.start_time,s.session_id', (hall_id, hall_id)).fetchall()
            self.finish_operation(conn, 'SESSIONS_VIEW', False)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'SESSIONS_VIEW', error)
        finally:
            conn.close()


    def save_film(self, record_id, title, genre, duration, age, description):
        conn = self.start_operation('FILM_SAVE', admin=True, write=True)
        try:
            title, genre = (title.strip(), genre.strip())
            duration = positive_int(duration, 'Длительность', 1440)
            if not title:
                raise CinemaError('Введите название фильма.')
            if len(title) > 200:
                raise CinemaError('Название фильма не должно превышать 200 символов.')
            if not genre or len(genre) > 50:
                raise CinemaError('Выберите жанр из списка.')
            if age not in [r['designation'] for r in conn.execute(queries.GET_RATINGS)]:
                raise CinemaError('Выберите возрастное ограничение.')
            if genre not in [r['name'] for r in conn.execute(queries.GET_GENRES)]:
                raise CinemaError('Выберите жанр из списка.')
            description = description.strip()
            if record_id:
                old = conn.execute(queries.GET_FILM, (record_id,)).fetchone()
                if not old:
                    raise CinemaError('Фильм удалён. Обновите список.')
                schedule = conn.execute(queries.FILM_SCHEDULE, (record_id,)).fetchall()
                for current, following in zip(schedule, schedule[1:]):
                    if current['film_id'] != record_id or current['hall_id'] != following['hall_id']:
                        continue
                    end_time = current['start_time'] + timedelta(minutes=duration)
                    if end_time > following['start_time']:
                        raise CinemaError('При такой длительности фильм пересекается со следующим сеансом.')
                conn.execute(queries.UPDATE_FILM, (title, genre, duration, age, description, record_id))
            else:
                record_id = conn.execute(queries.ADD_FILM, (title, genre, duration, age, description)).fetchone()['id']
            result = record_id
            self.finish_operation(conn, 'FILM_SAVE', True)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'FILM_SAVE', error)
        finally:
            conn.close()


    def save_hall(self, record_id, number, rows, columns):
        conn = self.start_operation('HALL_SAVE', admin=True, write=True)
        try:
            number = positive_int(number, 'Номер зала')
            rows = positive_int(rows, 'Количество рядов', 50)
            columns = positive_int(columns, 'Мест в ряду', 50)
            if record_id:
                old = conn.execute(queries.GET_HALL, (record_id,)).fetchone()
                if not old:
                    raise CinemaError('Зал удалён. Обновите список.')
                if rows != old['row_count'] or columns != old['seats_per_row']:
                    if conn.execute(queries.HALL_HAS_SALES, (record_id,)).fetchone():
                        raise CinemaError('В зале есть продажи. Изменять схему мест нельзя.')
                conn.execute(queries.UPDATE_HALL, (number, rows, columns, record_id))
            else:
                record_id = conn.execute(queries.ADD_HALL, (number, rows, columns)).fetchone()['id']
            result = record_id
            self.finish_operation(conn, 'HALL_SAVE', True)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'HALL_SAVE', error)
        finally:
            conn.close()


    def save_session(self, record_id, film_id, hall_id, day, time, price):
        conn = self.start_operation('SESSION_SAVE', admin=True, write=True)
        try:
            try:
                starts = datetime.strptime(day.strip() + ' ' + time.strip(), '%d.%m.%Y %H:%M')
            except ValueError:
                raise CinemaError('Введите дату ДД.ММ.ГГГГ и время ЧЧ:ММ.')
            price = ticket_price(price)
            now = conn.execute(queries.GET_CURRENT_TIME).fetchone()['current_time']
            if starts <= now:
                raise CinemaError('Начало сеанса должно быть в будущем.')
            film = conn.execute(queries.GET_FILM_DURATION, (film_id,)).fetchone()
            if not film:
                raise CinemaError('Выберите фильм из списка.')
            if not conn.execute(queries.FIND_HALL, (hall_id,)).fetchone():
                raise CinemaError('Выберите зал из списка.')
            if record_id:
                if not conn.execute(queries.FIND_SESSION, (record_id,)).fetchone():
                    raise CinemaError('Сеанс удалён. Обновите список.')
                if conn.execute(queries.SESSION_HAS_TICKETS, (record_id,)).fetchone():
                    raise CinemaError('На сеанс проданы билеты. Изменение запрещено.')
            end_time = starts + timedelta(minutes=film['duration_minutes'])
            for show in conn.execute(queries.HALL_SCHEDULE, (hall_id,)):
                if show['session_id'] == record_id:
                    continue
                show_end = show['start_time'] + timedelta(minutes=show['duration_minutes'])
                if starts < show_end and show['start_time'] < end_time:
                    raise CinemaError('В этом зале уже есть сеанс на указанное время.')
            if record_id:
                conn.execute(queries.UPDATE_SESSION, (film_id, hall_id, starts, price, record_id))
            else:
                record_id = conn.execute(queries.ADD_SESSION, (film_id, hall_id, starts, price)).fetchone()['id']
            result = record_id
            self.finish_operation(conn, 'SESSION_SAVE', True)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'SESSION_SAVE', error)
        finally:
            conn.close()


    def delete(self, kind, record_id):
        conn = self.start_operation('RECORD_DELETE', admin=True, write=True)
        try:
            if kind not in ('фильмы', 'залы', 'сеансы'):
                raise CinemaError('Неизвестный справочник.')
            if kind == 'залы':
                if conn.execute(queries.HALL_HAS_SESSIONS, (record_id,)).fetchone():
                    raise CinemaError('Нельзя удалить зал. Он используется в расписании.')
            result = conn.execute(queries.DELETE_RECORD[kind], (record_id,))
            if not result.rowcount:
                raise CinemaError('Запись уже удалена. Обновите список.')
            self.finish_operation(conn, 'RECORD_DELETE', True)
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'RECORD_DELETE', error)
        finally:
            conn.close()


    def seat_state(self, session_id):
        conn = self.start_operation('SEATS_VIEW', admin=False, write=False)
        try:
            session = conn.execute(queries.GET_SESSION_DETAILS, (session_id,)).fetchone()
            if not session:
                raise CinemaError('Сеанс удалён. Выберите другой сеанс.')
            seats = conn.execute(queries.GET_SESSION_SEATS, (session_id,)).fetchall()
            result = (session, seats)
            self.finish_operation(conn, 'SEATS_VIEW', False)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'SEATS_VIEW', error)
        finally:
            conn.close()


    def sell(self, session_id, ids, expected_price, expected_revision):
        conn = self.start_operation('TICKETS_SALE', admin=False, write=True)
        try:
            if not ids:
                raise CinemaError('Выберите хотя бы одно место.')
            if len(ids) != len(set(ids)):
                raise CinemaError('Одно и то же место выбрано дважды.')
            ids = list(ids)
            user_id = self.session['id']
            expected_price = ticket_price(expected_price)
            conn.execute(queries.LOCK_SESSION, (session_id,))
            session = conn.execute(queries.GET_SESSION_FOR_SALE, (session_id,)).fetchone()
            if not session:
                raise CinemaError('Сеанс удален. Выберите другой сеанс.')
            if session['start_time'] <= session['current_time']:
                raise CinemaError('Сеанс уже начался. Выберите другой сеанс.')
            if session['price'] != expected_price:
                raise CinemaError('Цена билета изменилась. Обновите данные сеанса.')
            if session['version'] != expected_revision:
                raise CinemaError('Данные сеанса изменились. Обновите схему и выберите места заново.')
            seats = conn.execute(queries.GET_SESSION_SEATS, (session_id,)).fetchall()
            occupied = {seat['id']: seat['occupied'] for seat in seats}
            for seat_id in ids:
                if seat_id not in occupied:
                    raise CinemaError('Такого места нет в выбранном зале.')
                if occupied[seat_id]:
                    raise CinemaError('Место уже продано. Обновите схему зала.')
            sale = conn.execute(queries.ADD_SALE, (user_id, session_id)).fetchone()['id']
            ticket_ids = []
            for seat_id in sorted(ids):
                ticket_ids.append(conn.execute(queries.ADD_TICKET, (sale, seat_id)).fetchone()['id'])
            if not ticket_ids:
                raise CinemaError('Продажа должна содержать хотя бы один билет.')
            result = (sale, ticket_ids, session['price'] * len(ids))
            self.finish_operation(conn, 'TICKETS_SALE', True)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'TICKETS_SALE', error)
        finally:
            conn.close()


    def report(self, start, end):
        conn = self.start_operation('REPORT_VIEW', admin=True, write=False)
        try:
            try:
                start = datetime.strptime(start.strip(), '%d.%m.%Y').date()
                end = datetime.strptime(end.strip(), '%d.%m.%Y').date()
            except ValueError:
                raise CinemaError('Введите даты периода в формате ДД.ММ.ГГГГ.')
            if start > end:
                raise CinemaError('Дата начала периода не должна быть позже даты окончания.')
            result = conn.execute(queries.GET_SALES_REPORT, (start, end)).fetchall()
            self.finish_operation(conn, 'REPORT_VIEW', False)
            return result
        except (ValueError, psycopg.Error) as error:
            self.cancel_operation(conn, 'REPORT_VIEW', error)
        finally:
            conn.close()
