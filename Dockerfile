# The base images are pinned by digest, so a rebuild under the same tag (Alpine/Python security updates) arrives as a
# Dependabot pull request instead of silently changing the published bot image.

# A stage of its own, so Dependabot updates uv like the Python image
FROM ghcr.io/astral-sh/uv:0.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

# Build: the locked dependencies and the bot, installed into /app/.venv
FROM python:3.15-alpine@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd AS build
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY README.md ./
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# Runtime: Python and the virtualenv only (same base image and digest as the build stage, so the venv's python link fits)
FROM python:3.15-alpine@sha256:0f9552bb28711333da16915ec146f5e6bb44a7fdac9ced15dc17c2e0206346dd
# The base image has no bytecode for the standard library, and as nobody the bot can't write it, so it would
# compile it on every start: ~35 s instead of ~10 s under the pod's CPU limit (75m)
RUN apk add --no-cache tini \
    && python -m compileall -q -j 0 "$(python -c "import sysconfig; print(sysconfig.get_path('stdlib'))")"
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER nobody
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["wkqb"]
