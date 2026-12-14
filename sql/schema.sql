BEGIN;

CREATE ROLE cinema_owner NOLOGIN;
CREATE ROLE cinema_admin NOLOGIN;
CREATE ROLE cinema_cashier NOLOGIN;

CREATE ROLE cinema_auth LOGIN PASSWORD 'CinemaAuth2026';
CREATE ROLE cinema_user_admin LOGIN PASSWORD 'Admin2026';
CREATE ROLE cinema_user_cashier LOGIN PASSWORD 'Kassir2026';

GRANT cinema_admin TO cinema_user_admin;
GRANT cinema_cashier TO cinema_user_cashier;
REVOKE ALL ON DATABASE cinema FROM PUBLIC;
GRANT CONNECT ON DATABASE cinema TO cinema_auth, cinema_admin, cinema_cashier;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA cinema AUTHORIZATION cinema_owner;
SET LOCAL ROLE cinema_owner;
SET LOCAL search_path = cinema, pg_catalog;

CREATE TABLE genres (
    genre_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE CHECK (trim(name) <> '')
);

CREATE TABLE age_ratings (
    age_rating_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    designation VARCHAR(3) NOT NULL UNIQUE CHECK (designation IN ('0+','6+','12+','16+','18+'))
);

CREATE TABLE films (
    film_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL CHECK (trim(title) <> ''),
    genre_id INTEGER NOT NULL REFERENCES genres(genre_id),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 1 AND 1440),
    age_rating_id INTEGER NOT NULL REFERENCES age_ratings(age_rating_id),
    description TEXT NOT NULL DEFAULT ''
);

CREATE UNIQUE INDEX films_title_unique
ON cinema.films (lower(trim(title)));

CREATE TABLE halls (
    hall_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    number INTEGER NOT NULL UNIQUE CHECK (number > 0),
    row_count INTEGER NOT NULL CHECK (row_count BETWEEN 1 AND 50),
    seats_per_row INTEGER NOT NULL CHECK (seats_per_row BETWEEN 1 AND 50)
);

CREATE TABLE sessions (
    session_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    film_id BIGINT NOT NULL REFERENCES films(film_id),
    hall_id BIGINT NOT NULL REFERENCES halls(hall_id),
    start_time TIMESTAMP NOT NULL CHECK (isfinite(start_time)),
    version INTEGER NOT NULL DEFAULT 1 CHECK (version > 0),
    ticket_price NUMERIC(10,2) NOT NULL CHECK (ticket_price > 0 AND ticket_price <> 'NaN')
);

CREATE TABLE roles (
    role_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(20) NOT NULL UNIQUE CHECK (name IN ('Администратор','Кассир'))
);

CREATE TABLE users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    login VARCHAR(50) NOT NULL UNIQUE CHECK (trim(login) <> ''),
    password_hash TEXT NOT NULL CHECK (length(password_hash) = 60),
    role_id INTEGER NOT NULL REFERENCES roles(role_id),
    db_login VARCHAR(63) NOT NULL UNIQUE CHECK (trim(db_login) <> ''),
    is_active BOOLEAN NOT NULL DEFAULT true
);

CREATE TABLE sales (
    sale_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id),
    session_id BIGINT NOT NULL REFERENCES sessions(session_id),
    sale_time TIMESTAMP NOT NULL DEFAULT LOCALTIMESTAMP
);

CREATE INDEX sales_time_idx ON sales(sale_time);
CREATE INDEX sales_session_idx ON sales(session_id);

CREATE TABLE seats (
    seat_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    row_number INTEGER NOT NULL CHECK (row_number > 0),
    seat_number INTEGER NOT NULL CHECK (seat_number > 0),
    UNIQUE (row_number, seat_number)
);

CREATE TABLE tickets (
    ticket_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id BIGINT NOT NULL REFERENCES sales(sale_id),
    seat_id BIGINT NOT NULL REFERENCES seats(seat_id),
    UNIQUE (sale_id, seat_id)
);

CREATE TABLE audit_log (
    log_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_time TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    user_login VARCHAR(50) NOT NULL,
    db_login VARCHAR(63) NOT NULL DEFAULT session_user,
    action VARCHAR(60) NOT NULL,
    result VARCHAR(10) NOT NULL CHECK (result IN ('SUCCESS','FAILED','DENIED')),
    details VARCHAR(500) NOT NULL DEFAULT '',
    user_id BIGINT REFERENCES users(user_id)
);

INSERT INTO roles(name) VALUES ('Администратор'), ('Кассир');
INSERT INTO age_ratings(designation) VALUES ('0+'),('6+'),('12+'),('16+'),('18+');
INSERT INTO genres(name) VALUES ('Комедия'),('Драма'),('Мелодрама'),('Фантастика'),('Триллер'),
('Мультфильм'),('Приключения'),('Документальный'),('Ужасы'),('Боевик');

INSERT INTO seats(row_number, seat_number)
SELECT row_number, seat_number
FROM generate_series(1, 50) AS row_number
CROSS JOIN generate_series(1, 50) AS seat_number;

GRANT USAGE ON SCHEMA cinema TO cinema_auth, cinema_admin, cinema_cashier;
GRANT SELECT ON roles TO cinema_auth, cinema_admin, cinema_cashier;

GRANT SELECT ON users TO cinema_auth;
GRANT SELECT (user_id, login, role_id, db_login, is_active) ON users TO cinema_admin, cinema_cashier;
GRANT SELECT ON genres, age_ratings, films, halls, sessions, seats, tickets TO cinema_admin, cinema_cashier;
GRANT INSERT, UPDATE, DELETE ON films, halls, sessions TO cinema_admin;
GRANT SELECT ON sales, audit_log TO cinema_admin;
GRANT SELECT (sale_id, user_id, session_id) ON sales TO cinema_cashier;

GRANT INSERT (user_id, session_id) ON sales TO cinema_admin, cinema_cashier;
GRANT INSERT (sale_id, seat_id) ON tickets TO cinema_admin, cinema_cashier;
GRANT INSERT (user_login, action, result, details, user_id) ON audit_log TO cinema_auth, cinema_admin, cinema_cashier;

COMMIT;