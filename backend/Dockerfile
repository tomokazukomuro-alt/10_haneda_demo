FROM docker.io/library/python:3.13-slim

WORKDIR /workspace/src

# パッケージインストール（curl はヘルスチェック用）
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
 && rm -rf /var/lib/apt/lists/*

# requirements.txt を先にコピーしてインストール（ソースと分離することでキャッシュを活用）
COPY src/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションコードをコピー
COPY src/ .

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]