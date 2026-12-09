FROM python:3.11-slim
WORKDIR /bench
ENV PYTHONDONTWRITEBYTECODE=1
COPY thermallink ./thermallink
COPY tests ./tests
COPY sample_data ./sample_data
ENTRYPOINT ["python", "-B", "-m", "thermallink"]
