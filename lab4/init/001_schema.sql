\getenv app_user INIT_APP_USER
\getenv app_password INIT_APP_PASSWORD
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'app_user', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'app_user')
\gexec
ALTER ROLE :"app_user" WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'app_password';
CREATE TABLE IF NOT EXISTS public.movies (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title VARCHAR(160) NOT NULL,
    year INTEGER NOT NULL CHECK (year >= 1888),
    genre VARCHAR(60) NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS movies_title_year_idx ON public.movies (lower(title), year);
GRANT CONNECT ON DATABASE :"DBNAME" TO :"app_user";
GRANT USAGE ON SCHEMA public TO :"app_user";
GRANT SELECT, INSERT ON public.movies TO :"app_user";
GRANT USAGE ON SEQUENCE public.movies_id_seq TO :"app_user";
INSERT INTO public.movies (title, year, genre) VALUES ('Довод', 2020, 'Фантастика') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Плохие парни навсегда', 2020, 'Боевик') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Не время умирать', 2021, 'Боевик') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Зверопой 2', 2021, 'Анимация') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Топ Ган: Мэверик', 2022, 'Боевик') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Кот в сапогах 2: Последнее желание', 2022, 'Анимация') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Барби', 2023, 'Комедия') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Оппенгеймер', 2023, 'Драма') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Дюна: Часть вторая', 2024, 'Фантастика') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Головоломка 2', 2024, 'Анимация') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Формула-1', 2025, 'Драма') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Зверополис 2', 2025, 'Анимация') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Проект «Конец света»', 2026, 'Фантастика') ON CONFLICT DO NOTHING;
INSERT INTO public.movies (title, year, genre) VALUES ('Дьявол носит Prada 2', 2026, 'Комедия') ON CONFLICT DO NOTHING;
