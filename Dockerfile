FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md LICENSE ./
COPY bountyharness ./bountyharness
COPY demo ./demo
COPY docs ./docs

RUN pip install --no-cache-dir -e ".[dev]"

ENV BH_LLM_PROVIDER=ollama
ENV BH_LLM_BASE_URL=http://host.docker.internal:11434

ENTRYPOINT ["bountyharness"]
CMD ["--help"]