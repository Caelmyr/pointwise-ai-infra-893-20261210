FROM python:3.11-slim
WORKDIR /tasting
ENV PYTHONPATH=/tasting/src PYTHONDONTWRITEBYTECODE=1
COPY . /tasting
EXPOSE 8080
CMD ["python3", "-m", "steeppanel", "--store", "/pantry/room.db", "serve", "--host", "0.0.0.0"]
