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

    oracle-health-check/
    ├── health_check.py      script da Fase 1
    ├── docker-compose.yml   Oracle XE + Grafana
    ├── requirements.txt     dependências Python (oracledb)
    ├── .env.example         valores de conexão usados no laboratório
    ├── gerar_pdf.py         junta o projeto em um PDF
    ├── sql/                 as 6 consultas, para rodar à mão no SQL Developer
    ├── grafana/             dashboard.json (Fase 2)
    ├── reports/             relatórios gerados (não vão para o Git)
    └── docs/                imagens do README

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

## Fase 2: Grafana

O Grafana sobe junto com o `docker-compose` em `http://localhost:3000` (usuário e senha iniciais: `admin` / `admin`), com o plugin `grafana-oracle-datasource`. O dashboard em `grafana/dashboard.json` tem 5 painéis: uso de tablespaces, top SQL, sessões bloqueadas, objetos inválidos e sessões inativas.

Os passos de configuração (usuário de monitoramento no Oracle, fonte de dados e importação do JSON) serão documentados aqui quando a fase terminar.

## Limitações

- O usuário precisa de acesso de leitura às views `V$` e `DBA_`.
- O relatório é uma foto do momento. Não substitui AWR nem ASH.
- O percentual de uso dos tablespaces é calculado sobre o tamanho máximo dos datafiles autoextensíveis (`MAXBYTES`). O limite real também depende do espaço livre em disco.
- A `V$SQL` tem uma linha por cursor filho, então o mesmo `sql_id` pode aparecer mais de uma vez no Top SQL.