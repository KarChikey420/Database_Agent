FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libgomp1 unixodbc \
    && curl -fsSLo /tmp/microsoft.deb https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb \
    && dpkg -i /tmp/microsoft.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && apt-get clean \
    && rm /tmp/microsoft.deb \
    && rm -rf /var/lib/apt/lists/*
COPY backend/requirements*.txt /app/backend/
RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 \
    && python -m pip install -r /app/backend/requirements.txt

RUN useradd --create-home --uid 10001 databridge \
    && mkdir -p /app/state/targets /app/state/chroma \
    && chown -R databridge:databridge /app/state
COPY backend/app /app/backend/app
COPY scripts/seed_demo.py /app/scripts/seed_demo.py
USER databridge
WORKDIR /app/backend
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
