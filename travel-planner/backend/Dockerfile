FROM python:3.11-slim AS build
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential
COPY requirements.txt ./requirements.txt
RUN --mount=type=cache,target=/root/.cache/pip pip install --prefix=/install -r requirements.txt

FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 && rm -rf /var/lib/apt/lists/*
# The copied dependencies include newer pip and setuptools metadata.
RUN python -m pip uninstall -y pip setuptools
COPY --from=build /install /usr/local
ENV NLTK_DATA=/usr/local/share/nltk_data
RUN python -m nltk.downloader -q -d /usr/local/share/nltk_data punkt punkt_tab stopwords
COPY app ./backend/app
COPY rag_v2 ./backend/rag_v2
EXPOSE 8002
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8002"]
