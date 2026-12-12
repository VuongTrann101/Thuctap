FROM python:3.11-alpine

WORKDIR /app
COPY controller.py /app/controller.py

EXPOSE 9105
CMD ["python3", "-u", "/app/controller.py"]
