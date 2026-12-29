FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY data ./data
COPY tools ./tools
ENV DEMO_MODE=1
EXPOSE 5000
CMD ["sh", "-c", "python app/main.py"]
