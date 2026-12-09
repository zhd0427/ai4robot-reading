FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8501
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home appuser
COPY app.py cloud_app.py db.py ./
COPY services ./services
COPY collectors ./collectors
COPY nodes ./nodes
COPY agents ./agents
COPY config ./config
COPY ui ./ui
COPY .streamlit/config.toml ./.streamlit/config.toml
USER appuser
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8501')+'/_stcore/health',timeout=4)"
CMD ["sh", "-c", "exec python -m streamlit run cloud_app.py --server.address=0.0.0.0 --server.port=${PORT:-8501}"]
