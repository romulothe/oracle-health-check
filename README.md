# Oracle Health Check

Script em Python que coleta métricas de saúde de um banco Oracle e gera um relatório em Markdown com um resumo em semáforo (🟢 🟡 🔴). O ambiente de teste roda em Docker: Oracle XE 21c e Grafana.

O projeto tem duas fases:

1. **Relatório em Markdown** (pronto): `health_check.py` consulta o banco e grava o relatório na pasta `reports/`.
2. **Dashboard no Grafana** (em andamento): painéis com as mesmas métricas, em `grafana/dashboard.json`.

## O que o script verifica

| Métrica | Fonte | Alerta |
|---|---|---|
| Uso de tablespaces | `DBA_DATA_FILES` + `DBA_FREE_SPACE` | 🔴 a partir de 85% · 🟡 a partir de 75% |
| Top 10 SQL por `BUFFER_GETS` | `V$SQL` | só informativo |
| Top 10 wait events | `V$SYSTEM_EVENT` | só informativo |
| Sessões bloqueadas | `V$SESSION` | 🔴 se houver alguma |
| Objetos inválidos | `DBA_OBJECTS` | 🟡 se houver algum |
| Sessões inativas de usuário | `V$SESSION` | 🟡 acima de 50 |

Os limites ficam na função `traffic_light()` do `health_check.py` e podem ser ajustados.

## Estrutura

```
    oracle-health-check/
    ├── health_check.py          script da Fase 1
    ├── docker-compose.yml       Oracle XE, exporter, Prometheus e Grafana
    ├── requirements.txt         dependências Python (oracledb)
    ├── .env.example             valores de conexão usados no laboratório
    ├── .gitignore               arquivos que não vão para o Git
    ├── README.md                este arquivo
    ├── sql/                     as 6 consultas, para rodar à mão no SQL Developer
    ├── exporter/                configuração e métricas do exporter (Fase 2)
    ├── prometheus/              prometheus.yml, coleta as métricas do exporter
    ├── grafana/                 dashboard.json e a fonte de dados provisionada
    ├── reports/                 relatórios gerados (não vão para o Git)
    └── docs/                    imagens do README
```

## Como rodar a Fase 1

Pré-requisitos: Docker Desktop e Python 3.

1. Suba os containers:

        docker compose up -d

2. Espere o banco ficar pronto (leva cerca de 2 minutos). No log deve aparecer `DATABASE IS READY TO USE!`:

        docker logs oracle-xe-ohc

3. Instale a dependência e rode o script:

        pip install -r requirements.txt
        python health_check.py

O relatório é gravado em `reports/report-AAAAMMDD-HHMM.md`.

## Exemplo de saída

Trecho de um relatório real, gerado em 23/12/2026 num banco recém-criado:

### Resumo

- 🟢 Tablespaces saudáveis (máx 1.02%)
- 🟢 Sessões bloqueadas: 0
- 🟢 Objetos inválidos: 0
- 🟢 Sessões inativas de usuário: 1

### Uso de Tablespaces

| tablespace_name | max_mb | used_mb | used_pct |
|---|---|---|---|
| SYSAUX | 32767.98 | 333.69 | 1.02 |
| SYSTEM | 32767.98 | 271.88 | 0.83 |
| UNDOTBS1 | 32767.98 | 36.06 | 0.11 |
| USERS | 32767.98 | 1 | 0 |

### Conexão

O script lê `DB_USER`, `DB_PASSWORD` e `DB_DSN` das variáveis de ambiente. Sem elas, usa os valores do `.env.example`: usuário `system`, senha `OraclePass1` e `localhost:1523/XEPDB1`.

O Oracle do container responde na porta **1523** do computador (`1523:1521` no `docker-compose.yml`). Se a 1523 já estiver ocupada na sua máquina, mude o primeiro número e ajuste o `DB_DSN`.

A senha do `system` vem da variável `ORACLE_PWD` do `docker-compose.yml`. Esses valores são só do laboratório. Não use no ambiente real.

## Fase 2: Dashboard no Grafana

O plugin de Oracle do Grafana é Enterprise (pago). Por isso a Fase 2 usa o caminho aberto: o exporter oficial da Oracle expõe as métricas, o Prometheus guarda o histórico e o Grafana desenha os painéis.

```
Oracle XE  →  oracle-exporter (9161)  →  Prometheus (9090)  →  Grafana (3000)
```

![Dashboard](docs/dashboard.png)

### Como rodar

1. Suba os containers: `docker compose up -d`
2. Crie o usuário de monitoramento (uma vez), conectado como `system` no `XEPDB1`:

```sql
CREATE USER ohc_mon IDENTIFIED BY "OhcMonPass1";
GRANT CREATE SESSION TO ohc_mon;
GRANT SELECT_CATALOG_ROLE TO ohc_mon;
```

3. Abra o Prometheus em http://localhost:9090/targets e confira se o alvo `oracle` está UP.
4. Abra o Grafana em http://localhost:3000. A fonte de dados Prometheus já vem configurada.
5. Importe o painel: **Dashboards → New → Import** e envie `grafana/dashboard.json`.

### Métricas

As consultas ficam em `exporter/ohc-metrics.yaml`: uso dos tablespaces (%), sessões bloqueadas, sessões inativas e objetos inválidos.

## Limitações

- O usuário precisa de acesso de leitura às views `V$` e `DBA_`.
- O relatório é uma foto do momento. Não substitui AWR nem ASH.
- O percentual de uso dos tablespaces é calculado sobre o tamanho máximo dos datafiles autoextensíveis (`MAXBYTES`). O limite real também depende do espaço livre em disco.
- A `V$SQL` tem uma linha por cursor filho, então o mesmo `sql_id` pode aparecer mais de uma vez no Top SQL.