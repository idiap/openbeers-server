# adapted from https://github.com/astral-sh/uv-docker-example/blob/main/multistage.Dockerfile

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS openbeers.backend.builder

ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_PYTHON_DOWNLOADS=0

WORKDIR /openbeers-server

RUN apt-get update
RUN apt-get install -y --no-install-recommends curl ca-certificates
RUN apt-get install -y --no-install-recommends postgresql libpq-dev python3-dev build-essential

ADD . /openbeers-server
ADD ./_config.yml /openbeers-server/config.yml

RUN uv sync --locked

FROM python:3.13-slim-bookworm AS openbeers.backend.production

WORKDIR /openbeers-server

RUN apt-get update
RUN apt-get install -y --no-install-recommends curl ca-certificates
RUN apt-get --no-install-recommends install --yes gfortran libglu1-mesa
RUN apt-get install -y --no-install-recommends postgresql libpq-dev python3-dev build-essential

COPY --from=openbeers.backend.builder --chown=openbeers-server:openbeers-server /openbeers-server/ /openbeers-server/
ENV PATH="/openbeers-server/.venv/bin:$PATH"

EXPOSE 8000

CMD ["/bin/bash", "launch.sh"]
