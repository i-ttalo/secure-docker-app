FROM python:3.13-alpine@sha256:83057c121ebd0ccd12511f81aeb7e3b36a36f81b9d0687f7b8fcc93935497768

RUN apk upgrade --no-cache

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt \
    && python -m pip uninstall -y pip

COPY app.py gunicorn.conf.py entrypoint.sh ./

RUN addgroup -S appgroup \
    && adduser -S appuser -G appgroup \
    && chmod 755 /app/entrypoint.sh

ENV PROMETHEUS_MULTIPROC_DIR=/tmp/prometheus

USER appuser

CMD ["/app/entrypoint.sh"]