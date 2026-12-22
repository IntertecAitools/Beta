# Superset with the Trino driver, which the stock image leaves out.
FROM apache/superset:latest
USER root
RUN uv pip install --python /app/.venv/bin/python --no-cache "trino>=0.333,<1"
COPY --chmod=755 start.sh /app/docker/beta-start.sh
USER superset
CMD ["/app/docker/beta-start.sh"]
