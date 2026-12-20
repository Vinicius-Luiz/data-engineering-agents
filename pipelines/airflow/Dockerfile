# Airflow num container só (standalone): scheduler, triggerer, dag-processor e UI juntos, metadados em SQLite.
FROM apache/airflow:slim-3.4.1-python3.12

# Driver ODBC 18 da Microsoft, para o bronze_load.py ler o SQL Server (repositório da Microsoft para Debian 13).
# ACCEPT_EULA=Y aceita a licença do msodbcsql18: sem isso, o pacote não instala.
USER root
RUN curl -fsSL -o /tmp/ms.deb https://packages.microsoft.com/config/debian/13/packages-microsoft-prod.deb \
 && dpkg -i /tmp/ms.deb && rm /tmp/ms.deb \
 && apt-get update \
 && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \
 && rm -rf /var/lib/apt/lists/*
USER airflow

# As mesmas bibliotecas dos jobs de pipelines/.
RUN pip install --no-cache-dir "duckdb>=1.5" "polars>=1.30" "pyarrow>=20" "sqlglot>=30" "pyyaml>=6" "arrow-odbc>=8" \
 && python -c "import duckdb; duckdb.execute('INSTALL postgres')"
