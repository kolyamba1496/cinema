CHECK_DATABASE_ROLE = """
SELECT rolsuper, rolcreaterole, rolcreatedb, rolbypassrls,
pg_has_role(current_user, 'cinema_owner', 'MEMBER') AS is_owner
FROM pg_roles WHERE rolname = current_user
"""

CHECK_CONNECTION = "SELECT 1 FROM cinema.users LIMIT 1"

ADD_AUDIT_EVENT = """
INSERT INTO cinema.audit_log (user_login, action, result, user_id)
VALUES (%s, %s, %s, (SELECT user_id FROM cinema.users WHERE login = %s))
"""

FIND_USER = """
SELECT user_id AS id, login, password_hash, r.name AS role, db_login, is_active
FROM cinema.users u JOIN cinema.roles r USING(role_id) WHERE login = %s
"""

CHECK_USER_ACCESS = """
SELECT user_id AS id, login, r.name AS role FROM cinema.users u JOIN cinema.roles r USING(role_id)
WHERE user_id = %s AND db_login = session_user AND is_active
"""

LOCK_SALE = "SELECT pg_advisory_xact_lock_shared(182731)"
LOCK_SESSION = "SELECT pg_advisory_xact_lock(%s::bigint + 1000000)"

LOCK_CHANGES = "SELECT pg_advisory_xact_lock(182731)"

ADD_SUCCESS_EVENT = """
INSERT INTO cinema.audit_log (user_login, action, result, user_id)
VALUES (%s, %s, 'SUCCESS', %s)
"""

GET_FILMS = """
SELECT film_id AS id, title, g.name AS genre, duration_minutes, a.designation AS age_rating, description
FROM cinema.films JOIN cinema.genres g USING(genre_id)
JOIN cinema.age_ratings a USING(age_rating_id)
WHERE position(lower(%s) in lower(title)) > 0 ORDER BY film_id
"""

GET_HALLS = """
SELECT hall_id AS id, number, row_count, seats_per_row,
row_count * seats_per_row AS capacity
FROM cinema.halls ORDER BY number
"""

GET_SESSIONS = """
SELECT s.session_id AS id, s.film_id, s.hall_id, s.start_time, s.start_time + f.duration_minutes * interval '1 minute' AS end_time,
s.ticket_price AS price, s.version, f.title, a.designation AS age_rating, f.duration_minutes,
h.number AS hall_number, h.row_count, h.seats_per_row,
EXISTS (SELECT FROM cinema.sales x WHERE x.session_id = s.session_id) AS has_sales
FROM cinema.sessions s JOIN cinema.films f ON f.film_id = s.film_id JOIN cinema.age_ratings a USING(age_rating_id)
JOIN cinema.halls h ON h.hall_id = s.hall_id
WHERE (%s::bigint IS NULL OR s.hall_id = %s)
"""

GET_FILM = "SELECT film_id FROM cinema.films WHERE film_id = %s FOR UPDATE"
GET_GENRES = "SELECT name FROM cinema.genres ORDER BY genre_id"
GET_RATINGS = "SELECT designation FROM cinema.age_ratings ORDER BY age_rating_id"

UPDATE_FILM = """
UPDATE cinema.films SET title = %s, genre_id = (SELECT genre_id FROM cinema.genres WHERE name = %s),
duration_minutes = %s, age_rating_id = (SELECT age_rating_id FROM cinema.age_ratings WHERE designation = %s),
description = %s WHERE film_id = %s
"""

ADD_FILM = """
INSERT INTO cinema.films (title, genre_id, duration_minutes, age_rating_id, description)
VALUES (%s, (SELECT genre_id FROM cinema.genres WHERE name = %s), %s,
(SELECT age_rating_id FROM cinema.age_ratings WHERE designation = %s), %s)
RETURNING film_id AS id
"""

GET_HALL = "SELECT row_count, seats_per_row FROM cinema.halls WHERE hall_id = %s FOR UPDATE"

UPDATE_HALL = """
UPDATE cinema.halls SET number = %s, row_count = %s, seats_per_row = %s
WHERE hall_id = %s
"""

ADD_HALL = """
INSERT INTO cinema.halls (number, row_count, seats_per_row)
VALUES (%s, %s, %s) RETURNING hall_id AS id
"""

GET_CURRENT_TIME = "SELECT clock_timestamp()::timestamp AS current_time"
GET_FILM_DURATION = "SELECT duration_minutes FROM cinema.films WHERE film_id = %s"
FIND_HALL = "SELECT hall_id AS id FROM cinema.halls WHERE hall_id = %s"
FIND_SESSION = "SELECT session_id AS id FROM cinema.sessions WHERE session_id = %s FOR UPDATE"
SESSION_HAS_TICKETS = "SELECT 1 FROM cinema.sales WHERE session_id = %s LIMIT 1"

UPDATE_SESSION = """
UPDATE cinema.sessions SET film_id = %s, hall_id = %s, start_time = %s,
ticket_price = %s, version = version + 1 WHERE session_id = %s
"""

ADD_SESSION = """
INSERT INTO cinema.sessions (film_id, hall_id, start_time, ticket_price)
VALUES (%s, %s, %s, %s) RETURNING session_id AS id
"""

HALL_HAS_SESSIONS = "SELECT session_id AS id FROM cinema.sessions WHERE hall_id = %s LIMIT 1"

GET_SESSION_DETAILS = """
SELECT s.session_id AS id, s.version, s.ticket_price AS price, s.start_time,
h.row_count, h.seats_per_row, f.title, a.designation AS age_rating, h.number AS hall_number
FROM cinema.sessions s JOIN cinema.halls h ON h.hall_id = s.hall_id
JOIN cinema.films f ON f.film_id = s.film_id JOIN cinema.age_ratings a USING(age_rating_id) WHERE s.session_id = %s
"""

GET_SESSION_SEATS = """
SELECT p.seat_id AS id, p.row_number, p.seat_number,
EXISTS (SELECT FROM cinema.tickets t JOIN cinema.sales a USING(sale_id)
        WHERE a.session_id = s.session_id AND t.seat_id = p.seat_id) AS occupied
FROM cinema.sessions s JOIN cinema.halls h USING(hall_id)
JOIN cinema.seats p ON p.row_number <= h.row_count AND p.seat_number <= h.seats_per_row
WHERE s.session_id = %s ORDER BY p.row_number, p.seat_number
"""

GET_SESSION_FOR_SALE = """
SELECT session_id AS id, start_time, ticket_price AS price, version,
clock_timestamp()::timestamp AS current_time
FROM cinema.sessions WHERE session_id = %s
"""

ADD_SALE = """
INSERT INTO cinema.sales (user_id, session_id) VALUES (%s, %s) RETURNING sale_id AS id
"""

ADD_TICKET = """
INSERT INTO cinema.tickets (sale_id, seat_id) VALUES (%s, %s) RETURNING ticket_id AS id
"""

GET_SALES_REPORT = """
SELECT a.sale_time::date AS date, f.film_id, f.title,
COUNT(t.ticket_id) AS quantity, SUM(s.ticket_price) AS revenue
FROM cinema.tickets t JOIN cinema.sales a ON a.sale_id = t.sale_id
JOIN cinema.sessions s ON s.session_id = a.session_id
JOIN cinema.films f ON f.film_id = s.film_id
WHERE a.sale_time >= %s::date AND a.sale_time < (%s::date + INTERVAL '1 day')
GROUP BY a.sale_time::date, f.film_id, f.title
ORDER BY date, f.title, f.film_id
"""

DELETE_RECORD = {
    "фильмы": "DELETE FROM cinema.films WHERE film_id = %s",
    "залы": "DELETE FROM cinema.halls WHERE hall_id = %s",
    "сеансы": "DELETE FROM cinema.sessions WHERE session_id = %s",
}

HALL_HAS_SALES = """
SELECT 1 FROM cinema.sessions
JOIN cinema.sales USING (session_id)
WHERE hall_id = %s LIMIT 1
"""

HALL_SCHEDULE = """
SELECT session_id, start_time, duration_minutes
FROM cinema.sessions
JOIN cinema.films USING (film_id)
WHERE hall_id = %s
"""

FILM_SCHEDULE = """
SELECT hall_id, film_id, start_time
FROM cinema.sessions
WHERE hall_id IN (SELECT hall_id FROM cinema.sessions WHERE film_id = %s)
ORDER BY hall_id, start_time
"""
