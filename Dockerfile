FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
LABEL org.opencontainers.image.source="https://github.com/rxlee123/llm-cost-mcp-server" \
      io.modelcontextprotocol.server.name="io.github.rxlee123/llm-cost-mcp-server"
COPY src ./src
ENV PYTHONPATH=/app/src
RUN groupadd -g 65532 mcp && useradd -u 65532 -g mcp --no-create-home mcp
USER mcp
ENTRYPOINT ["python", "-m", "llm_cost_mcp_server.server"]
