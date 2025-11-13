FROM python 3.12

RUN usseradd -m -u 1001 botuser && \
    mkdir -p /app && \
    chown botuser:botuser /app

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt .

COPY --chown=botuser:botuser src/ .

CMD ["python", "-u", "bot.py"]
