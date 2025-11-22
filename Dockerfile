# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Встановлюємо залежності
RUN pip install --no-cache-dir pymongo

# Копіюємо весь проект (краще, ніж копіювати файли по одному)
COPY . .

# Значення за замовчуванням
ENV HTTP_HOST=0.0.0.0 \
    HTTP_PORT=3000 \
    SOCKET_HOST=0.0.0.0 \
    SOCKET_PORT=5000 \
    MONGO_URI=mongodb://mongo:27017 \
    MONGO_DB=messagesdb \
    MONGO_COLL=messages

# Створюємо користувача та налаштовуємо права
RUN useradd -ms /bin/bash appuser && chown -R appuser /app
USER appuser

EXPOSE 3000 5000

CMD ["python", "main.py"]
