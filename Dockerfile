FROM python:3.12-alpine@sha256:3ed2b2d6f92e4b4fce1ae0ea0e6759f05799626387ec288962e947565ab7d3dc
RUN apk upgrade --no-cache \
    && addgroup -g 10001 mailtrack \
    && adduser -D -H -u 10001 -G mailtrack mailtrack \
    && mkdir -p /data \
    && chown 10001:10001 /data
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir "pip==26.3.1" \
    && pip install --no-cache-dir --require-hashes -r requirements.lock \
    && pip check \
    && python -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python3.12/ensurepip
COPY smart_email_tracker/ ./smart_email_tracker/
COPY LICENSE THIRD_PARTY_NOTICES.md ./
ENV SET_DATABASE_URL=sqlite:////data/tracker.db \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
LABEL org.opencontainers.image.source="https://github.com/roelsroels/mailtrack" \
    org.opencontainers.image.licenses="MIT"
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "smart_email_tracker.main:app", "--host", "0.0.0.0", "--port", "8000"]
