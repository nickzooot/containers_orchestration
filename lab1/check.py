"""Сборка обоих образов и проверка на локальном Docker Engine."""

import json
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parent
TITLE = "Кино на крыше"
GENRE = "Проверочный жанр"


def docker(*args, build_log=False):
    command = ["docker", *map(str, args)]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT if build_log else subprocess.PIPE,
                            encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"{' '.join(command)}\n{result.stdout}\n{result.stderr or ''}")
    return result.stdout.strip()


def build(context, dockerfile, tag):
    return docker("build", "--progress=plain", "-f", context / dockerfile, "-t", tag, context, build_log=True)


def http(url, fields=None):
    body = None if fields is None else urlencode(fields).encode("ascii")
    with urlopen(url, data=body, timeout=5) as response:
        return response.read().decode("utf-8")


@contextmanager
def run_container(image, volume):
    container = docker("run", "-d", "-p", "127.0.0.1::8000", "--mount",
                       f"type=volume,source={volume},target=/data", image)
    try:
        url = "http://" + docker("port", container, "8000/tcp")
        for _ in range(60):
            try:
                http(url)
                break
            except (URLError, ConnectionError, TimeoutError):
                time.sleep(0.25)
        else:
            raise RuntimeError(f"Сервер не ответил.\n{docker('logs', container)}")
        yield container, url
    finally:
        docker("rm", "-f", container)


def verify_volume(image, expected_uid, expect_report):
    volume = "cinema-check-" + uuid.uuid4().hex
    docker("volume", "create", volume)
    try:
        with run_container(image, volume) as (first, url):
            uid = docker("exec", first, "id", "-u")
            assert uid == expected_uid, (image, uid)
            docs = docker("exec", first, "python", "-c",
                          "import json, pathlib; print(json.dumps([pathlib.Path(x).is_file() for x in ('README.md','lab1.pdf')]))")
            assert json.loads(docs) == [expect_report, expect_report], (image, docs)
            assert "Каталог фильмов · 14" in http(url)
            page = http(url + "/movies", {"title": TITLE, "year": 2018, "genre": GENRE})
            assert "Каталог фильмов · 15" in page
            expected = [{"title": TITLE, "year": 2018, "genre": GENRE}]
            assert json.loads(docker("exec", first, "cat", "/data/added_movies.json")) == expected
        with run_container(image, volume) as (second, url):
            assert first != second
            page = http(url + "/draw?" + urlencode({"genre": GENRE}))
            assert f'id="draw-title">{TITLE}</h2>' in page
            mount = json.loads(docker("inspect", second))[0]["Mounts"]
            assert any(m["Type"] == "volume" and m["Name"] == volume and m["Destination"] == "/data" for m in mount)
        size = int(docker("image", "inspect", "--format", "{{.Size}}", image))
        print(f"{image}: UID {uid}, {size / 2**20:.1f} MiB. Новый контейнер выбрал «{TITLE}».", flush=True)
    finally:
        docker("volume", "rm", volume)


def verify_cache(log, expect_cached):
    step = re.search(r"^(#\d+) \[[^\]]+\] RUN python -m pip install", log, re.MULTILINE)
    if not step:
        raise RuntimeError("BuildKit не показал шаг установки зависимостей.\n" + log)
    outcome = re.search(rf"^{step[1]} (CACHED|DONE)\b", log, re.MULTILINE)
    assert outcome and (outcome[1] == "CACHED") == expect_cached, log
    return outcome[1]


def main():
    if docker("info", "--format", "{{.OSType}}") != "linux":
        raise RuntimeError("Нужен работающий Docker в режиме Linux-контейнеров.")
    print("Docker Engine", docker("version", "--format", "{{.Server.Version}}"), flush=True)
    with tempfile.TemporaryDirectory(prefix="cinema-check-") as tmp:
        context = Path(tmp) / "lab1"
        shutil.copytree(ROOT, context, ignore=shutil.ignore_patterns(".venv", "data", "__pycache__", ".git"))
        variants = [("good", "Dockerfile", "10001"), ("bad", "Dockerfile.bad", "0")]
        for variant, dockerfile, uid in variants:
            image = f"itmo-cinema:{variant}"
            print(f"Сборка {image}…", flush=True)
            build(context, dockerfile, image)
            verify_volume(image, uid, variant == "bad")

        template = context / "templates" / "index.html"
        content = template.read_text(encoding="utf-8")
        assert "Что смотрим?" in content
        template.write_text(content.replace("Что смотрим?", "Выбрать фильм " + uuid.uuid4().hex[:8]), encoding="utf-8")
        for variant, dockerfile, _ in variants:
            tag = "cinema-cache-check:" + uuid.uuid4().hex
            log = build(context, dockerfile, tag)
            try:
                status = verify_cache(log, variant == "good")
                print(f"{variant}: pip после изменения текста кнопки — {status}", flush=True)
            finally:
                docker("image", "rm", tag)


if __name__ == "__main__":
    main()
