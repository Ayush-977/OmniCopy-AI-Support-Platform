FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HOME=/home/omnicopy \
    HF_HOME=/home/omnicopy/.cache/huggingface

WORKDIR /app

RUN groupadd --system omnicopy \
    && useradd --system --gid omnicopy --create-home omnicopy

COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=omnicopy:omnicopy . .

RUN mkdir -p /home/omnicopy/.cache/huggingface \
    && chown -R omnicopy:omnicopy /home/omnicopy /app

USER omnicopy

EXPOSE 8000 8501

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
