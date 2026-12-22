# The base images are pinned by digest, so a rebuild under the same tag (Alpine/Python security updates) arrives as a
# Dependabot pull request instead of silently changing the published bot image.

# A stage of its own, so Dependabot updates uv like the Python image
FROM ghcr.io/astral-sh/uv:0.14@sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f AS uv

# Build: the locked dependencies and the bot, installed into /app/.venv
FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b AS build
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# Runtime: Python and the virtualenv only (same base image and digest as the build stage, so the venv's python link fits)
FROM python:3.15-alpine@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b
# The base image has no bytecode for the standard library, and as nobody the bot can't write it, so it would
# compile it on every start: ~35 s instead of ~10 s under the pod's CPU limit (75m)
RUN apk add --no-cache tini \
    && python -m compileall -q -j 0 "$(python -c "import sysconfig; print(sysconfig.get_path('stdlib'))")"
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER nobody
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["wkqb"]
