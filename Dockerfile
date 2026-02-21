# Используем официальный образ Python
FROM python:3.10-slim

# Указываем рабочую папку внутри сервера
WORKDIR /app

# Сначала копируем только зависимости, чтобы ускорить сборку
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем все остальные файлы (твой main.py)
COPY . .

# Команда, которая запустит твоего бота
CMD ["python", "main.py"]