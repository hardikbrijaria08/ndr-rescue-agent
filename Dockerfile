FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --create-home rescue \
    && mkdir -p /data && chown rescue:rescue /data
COPY server.py engine.py dialogue.py words.py eval_api.py privacy.py brand_policy.py brands.json index.html ui.js ./
USER rescue
ENV RESCUE_DATA=/data PORT=8501 NO_BROWSER=1 HIDE_LINK=1
EXPOSE 8501
CMD ["python","server.py"]
