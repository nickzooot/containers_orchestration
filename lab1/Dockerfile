FROM python:3.13.15-slim-bookworm
WORKDIR /app
ENV MOVIE_HOST=0.0.0.0 MOVIE_DATA_DIR=/data PYTHONDONTWRITEBYTECODE=1
RUN groupadd --gid 10001 cinema \
    && useradd --uid 10001 --gid cinema --no-create-home cinema \
    && install -d -m 2775 -o cinema -g cinema /data
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app.py movies.py ./
COPY templates/ templates/
USER cinema
EXPOSE 8000
CMD ["python", "app.py"]
