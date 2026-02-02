FROM python:3.12-slim

LABEL maintainer="Esa Varemo <esa@kuivanto.fi>"

EXPOSE 6544

# Install uv from official image
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /

ADD . /tilaushallinta
WORKDIR /tilaushallinta

RUN groupadd -r tilausapp && useradd -r -g tilausapp tilausapp && \
    chown tilausapp:tilausapp /tilaushallinta && \
    apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        python3-dev \
        libffi-dev \
        default-libmysqlclient-dev \
        pkg-config && \
    rm -rf /var/lib/apt/lists/* && \
    uv pip install --system -e .

USER tilausapp
CMD ["pserve", "development_mysql.ini"]

VOLUME /tilaushallinta/config
VOLUME /tilaushallinta/extfiles
