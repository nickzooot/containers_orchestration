# Лабораторная работа № 4. More Kubernetes

[Условие](lab4.pdf). В Kubernetes перенесена «Кино-рулетка» из [ЛР 2](../lab2): веб-приложение Flask выбирает фильм по жанру и добавляет фильмы в PostgreSQL.

## Состав решения

В namespace `lab4` работают два Deployment: `cinema` и `postgres`, по одной реплике. Init-контейнер `migrate` в Pod приложения ждёт готовности PostgreSQL, создаёт таблицу и начальный каталог. Основной контейнер запускается только после успешной миграции. Повторная миграция не удаляет данные и не дублирует начальные фильмы.

| Требование | Реализация |
| --- | --- |
| Минимум два Deployment | `cinema-deployment.yml`, `postgres-deployment.yml` |
| Собственный образ | `lab4-cinema:1.0.0`, сборка из `Dockerfile` с исходниками ЛР 2 |
| Контейнер и init-контейнер в одном Deployment | `cinema` + `migrate` |
| Volume | PVC `postgres-data` на 1 ГиБ и ConfigMap `cinema-init` со скриптами в `/init` |
| ConfigMap и Secret | У каждого контейнера своя пара ресурсов, подключённая через `envFrom` |
| Service | ClusterIP `postgres:5432`, NodePort `cinema:80` → порт контейнера 8000 |
| Liveness / Readiness | У обоих Deployment; дополнительно Startup |
| Дополнительные labels | `lab=lab4`, `app.kubernetes.io/part-of=cinema`, `app.kubernetes.io/component` |

Каждый контейнер получает настройки через `envFrom` из своих ConfigMap и Secret. Имя базы `cinema` указали трижды, потому что [приложение](cinema-web-config.yml) читает его из `DB_NAME`, [скрипт миграции](migrate-config.yml) — из `PGDATABASE`, а [PostgreSQL](postgres-config.yml) — из `POSTGRES_DB`.

В [cinema-web-secret](cinema-web-secret.yml) лежат только логин и пароль приложения. У него есть права на чтение и добавление фильмов. Скрипт миграции подключается к базе как администратор и создаёт роль для приложения. Поэтому в [migrate-secret](migrate-secret.yml) указали обе пары учётных данных, а в [postgres-secret](postgres-secret.yml) — только данные администратора. Пароли учебные и подходят только для локального стенда.

Readiness приложения вызывает `/health`, который проверяет таблицу в БД. Liveness проверяет TCP-порт веб-сервера: недоступная БД исключает приложение из готовых адресов Service, не вызывая перезапуски работающего веб-сервера. Startup даёт контейнерам время на запуск. PostgreSQL использует PVC и стратегию `Recreate`, чтобы старый и новый Pod не писали одновременно в один каталог.

## Запуск в Minikube

Нужны Docker, [Minikube](https://minikube.sigs.k8s.io/docs/start/) и kubectl; для проверки HTTP используется curl. Команды выполняются из корня репозитория `containers_orchestration`:

```bash
minikube start -p lab4 --driver=docker --cpus=2 --memory=3072
minikube -p lab4 image build -f lab4/Dockerfile -t lab4-cinema:1.0.0 .
kubectl --context lab4 apply -k lab4
kubectl --context lab4 -n lab4 rollout status deployment/postgres --timeout=240s
kubectl --context lab4 -n lab4 rollout status deployment/cinema --timeout=240s
kubectl --context lab4 -n lab4 get deployments,pods,services,pvc
kubectl --context lab4 -n lab4 logs deployment/cinema -c migrate
```

Для запуска Minikube под root требуется добавить `--force` к `minikube start`. При обычном запуске от пользователя этот флаг не нужен. Команды всегда явно выбирают контекст `lab4`.

Альтернативная сборка с загрузкой образа в кластер:

```bash
docker build -f lab4/Dockerfile -t lab4-cinema:1.0.0 .
minikube -p lab4 image load lab4-cinema:1.0.0
```

У приложения `imagePullPolicy: Never`: образ должен быть собран или загружен в профиль `lab4` до запуска Pod. PostgreSQL и init-контейнер используют публичный `postgres:16-alpine`.

`kubectl apply -k lab4` генерирует ConfigMap из файлов `init/` и подставляет имя с хешем в Deployment. При изменении миграции новый хеш вызывает обновление Pod. Применять каталог нужно через `-k`, а не `-f`.

## Открытие приложения

В отдельном терминале:

```bash
kubectl --context lab4 -n lab4 port-forward service/cinema 8084:80
```

Открыть [http://127.0.0.1:8084](http://127.0.0.1:8084). Выбрать жанр, нажать «Что смотрим?», затем добавить свой фильм. Для проверки HTTP:

```bash
curl -fsS http://127.0.0.1:8084/health
```

Другой способ доступа: `minikube -p lab4 service cinema -n lab4 --url`. В зависимости от платформы команда может поддерживать туннель; терминал нужно оставить открытым.

## Проверка вручную

Проверить манифесты, готовность Pod и успешное завершение init-контейнера:

```bash
kubectl --context lab4 apply --dry-run=server -k lab4
kubectl --context lab4 -n lab4 get pods,pvc
kubectl --context lab4 -n lab4 describe pod -l app.kubernetes.io/name=cinema
kubectl --context lab4 -n lab4 logs deployment/cinema -c migrate
```

У обоих Pod ожидается `1/1 Running`, у PVC — `Bound`, у init-контейнера `migrate` — `Completed` и `Exit Code: 0`. При работающем `port-forward` проверить `/health` командой выше; ожидается JSON с `status: ok` и `database: ready`. Выбор по жанру и добавление фильма проверяются в браузере. Повторное добавление фильма с теми же названием и годом должно показать ошибку дубликата.

Для проверки сохранения данных сначала добавить фильм в браузере, затем пересоздать Pod PostgreSQL. На время проверки учебная база будет недоступна:

```bash
kubectl --context lab4 -n lab4 scale deployment/postgres --replicas=0
kubectl --context lab4 -n lab4 wait --for=delete pod -l app.kubernetes.io/name=postgres --timeout=120s
kubectl --context lab4 -n lab4 scale deployment/postgres --replicas=1
kubectl --context lab4 -n lab4 rollout status deployment/postgres --timeout=240s
kubectl --context lab4 -n lab4 wait --for=condition=Ready pod -l app.kubernetes.io/name=cinema --timeout=120s
```

Обновить страницу: добавленный фильм должен остаться в каталоге. Самопроверочные скрипты для запуска приложения не требуются. Файлы `init/migrate.sh` и `init/001_schema.sql` нужны при запуске: Kubernetes автоматически подключает их к init-контейнеру через ConfigMap.

## Проверка настроек

Собрали манифесты командой `kubectl kustomize lab4` и сравнили переменные до и после перехода на `envFrom`. У приложения и миграции осталось по 7 переменных, у PostgreSQL — 4. Все имена и значения совпали. В окружении приложения нет пароля администратора.

В PowerShell можно посмотреть, откуда каждый контейнер берёт настройки, без вывода паролей.

```powershell
kubectl kustomize lab4 | Select-String 'envFrom:' -Context 0,4
```

## Первый запуск в Minikube

Скриншоты и логи ниже сделаны до разделения настроек. На них ещё видны общие `cinema-config` и `cinema-secret`.

Стенд запущен и проверен 14 декабря 2026 года: Minikube 1.39.0, Kubernetes 1.37.0, Docker 29.10.0, containerd 2.3.4 внутри ноды. Использован отдельный Docker-профиль `lab4` с 2 CPU и 3072 MiB памяти. Собственный образ собран командой `docker build` и загружен через `minikube image load`; [лог сборки](screenshots/build.txt).

Оба Deployment имеют `1/1` доступных реплик, оба Pod — `1/1 Running`, без перезапусков контейнеров. PVC `postgres-data` находится в состоянии `Bound`.

![Ресурсы Minikube](screenshots/01-resources.png)

Init-контейнер `migrate` завершился с `Exit Code: 0`. После повторной миграции все 14 начальных вставок вернули `INSERT 0 0`, то есть дубликаты не появились. В каталоге осталось 15 фильмов: 14 исходных и один добавленный проверкой. У роли `cinema_app` значения `rolsuper` и `rolcreatedb` равны `false`.

![Init-контейнер, пробы и данные после перезапуска](screenshots/02-probes-summary.png)

В браузере проверены выбор жанра «Фантастика» и кнопка выбора фильма. Страница ответила HTTP 200 и показала фильм выбранного жанра.

![Кино-рулетка в браузере](screenshots/03-app.png)

Автоматическая проверка завершилась `ALL CHECKS PASSED`. Подтверждены добавление фильма, отклонение дубликата, переход Readiness в false при остановке БД, отсутствие перезапуска веб-контейнера при этом сбое, сохранение фильма после пересоздания PostgreSQL и после перезапуска приложения с повторной миграцией.

![Результаты автоматической проверки](screenshots/validation.png)

Исходные данные: [ресурсы](screenshots/01-resources.txt), [полный describe Pod, миграция и SQL-проверка](screenshots/02-init-probes.txt), [выдержки для изображения](screenshots/02-probes-summary.txt), [проверка браузера](screenshots/browser.txt), [полный протокол валидации](screenshots/validation.txt). Изображения вывода команд оформлены из этих сохранённых текстов; снимок приложения сделан в Chromium. В протоколе валидации прежний Pod приложения ещё находится в `Terminating` сразу после rollout; в итоговом снимке ресурсов он уже удалён.

На текущей машине инструменты и конфигурация проверочного кластера размещены в `/tmp`, без изменения глобального kubeconfig. Чтобы обратиться именно к уже запущенному стенду из нового терминала:

```bash
export PATH=/tmp/lab4-tools/bin:$PATH
export MINIKUBE_HOME=/tmp/lab4-runtime
export KUBECONFIG=/tmp/lab4-runtime/kubeconfig
minikube -p lab4 status
kubectl --context lab4 -n lab4 get pods
```

Эти пути временные: после очистки `/tmp` стенд нужно создать заново по разделу запуска. На момент проверки оставлен работающий `port-forward` на [http://127.0.0.1:8084](http://127.0.0.1:8084); при его остановке использовать команду из раздела открытия приложения.

## Удаление стенда

```bash
kubectl --context lab4 delete namespace lab4
minikube delete -p lab4
```

Удаление namespace удаляет PVC, а удаление профиля — весь локальный кластер и его данные. Обычное пересоздание Pod PostgreSQL сохраняет PVC. Для изменения учебных паролей уже инициализированной БД недостаточно отредактировать Secret: потребуется изменить пароль роли в PostgreSQL или создать чистый стенд.
