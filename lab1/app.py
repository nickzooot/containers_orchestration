import json
import os
import random
from datetime import date
from pathlib import Path

from filelock import FileLock
from flask import Flask, redirect, render_template, request, url_for

from movies import MOVIES


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
data_dir = Path(os.environ.get("MOVIE_DATA_DIR", Path(__file__).with_name("data")))
data_dir.mkdir(parents=True, exist_ok=True)
catalog_file = data_dir / "added_movies.json"
catalog_lock = FileLock(data_dir / ".catalog.lock", mode=0o664)


def read_added():
    try:
        return json.loads(catalog_file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def page(catalog, *, genre="", pick=None, error="", status=200):
    return render_template(
        "index.html", catalog=catalog, genres=sorted({m["genre"] for m in catalog}),
        genre=genre, pick=pick, error=error, current_year=date.today().year,
    ), status


@app.get("/")
def index():
    with catalog_lock:
        catalog = MOVIES + read_added()
    return page(catalog, genre=request.args.get("genre", ""))


@app.get("/draw")
def draw():
    with catalog_lock:
        catalog = MOVIES + read_added()
    genre = request.args.get("genre", "")
    pool = [m for m in catalog if not genre or m["genre"] == genre]
    if not pool:
        return page(catalog, error="В этом жанре пока нет фильмов. Выберите другой жанр или добавьте фильм.")
    previous = request.args.get("previous")
    if len(pool) > 1:
        pool = [m for m in pool if f"{m['year']}:{m['title']}" != previous]
    return page(catalog, genre=genre, pick=random.choice(pool))


@app.post("/movies")
def add_movie():
    title = request.form.get("title", "").strip()
    genre = request.form.get("genre", "").strip()
    year = request.form.get("year", type=int)
    with catalog_lock:
        added = read_added()
        catalog = MOVIES + added
        valid_year = year is not None and 1888 <= year <= date.today().year
        if not (0 < len(title) <= 160 and 0 < len(genre) <= 60 and valid_year):
            return page(catalog, error="Введите название, жанр и год выхода фильма.", status=400)
        if any(m["title"].casefold() == title.casefold() and m["year"] == year for m in catalog):
            return page(catalog, error="Фильм с таким названием и годом уже есть в каталоге.", status=409)
        genre = next((m["genre"] for m in catalog if m["genre"].casefold() == genre.casefold()), genre)
        added.append({"title": title, "year": year, "genre": genre})
        # Сначала записываем весь JSON. Прерывание записи не испортит прежний каталог.
        temporary = catalog_file.with_suffix(".tmp")
        temporary.unlink(missing_ok=True)
        temporary.write_text(json.dumps(added, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(catalog_file)
    return redirect(url_for("index", genre=genre, added=1), code=303)


if __name__ == "__main__":
    from waitress import serve

    serve(app, host=os.environ.get("MOVIE_HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8000")))
