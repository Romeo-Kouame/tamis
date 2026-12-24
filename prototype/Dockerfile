FROM python:3.14-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /bin/uv
WORKDIR /app
COPY requirements.txt .
RUN uv pip install --system --no-cache --compile-bytecode -r requirements.txt
COPY main.py traitement.py ./
RUN useradd --create-home tamis
USER tamis
ENV MPLCONFIGDIR=/tmp/mpl PYTHONUNBUFFERED=1
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
