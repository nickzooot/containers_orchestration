# Build from the repository root: minikube -p lab4 image build -f lab4/Dockerfile -t lab4-cinema:1.0.0 .
FROM python:3.13.15-slim-bookworm
WORKDIR /app
ENV MOVIE_HOST=0.0.0.0 PORT=8000 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN groupadd --gid 10001 cinema \
    && useradd --uid 10001 --gid cinema --no-create-home cinema
COPY lab2/requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY lab2/app.py lab2/movies.py ./
COPY lab2/templates/ templates/
USER cinema
EXPOSE 8000
CMD ["python", "app.py"]
