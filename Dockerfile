FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

RUN groupadd --gid 10001 streamlit \
    && useradd --uid 10001 --gid streamlit --create-home streamlit \
    && install -d -o streamlit -g streamlit /app/data

COPY src/ ./src/
COPY app/ ./app/
COPY run_pipeline.py ./

USER streamlit
EXPOSE 8501

CMD ["sh", "-c", "exec streamlit run app/dashboard.py --server.port=\"${PORT:-8501}\" --server.address=0.0.0.0 --server.headless=true"]
