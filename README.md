# Oracle Health Check

Script em Python que coleta métricas de saúde de um banco Oracle e gera um relatório em Markdown com um resumo em semáforo (🟢 🟡 🔴). O ambiente de teste roda em Docker: Oracle XE 21c e Grafana.

O projeto tem três partes:

1. **Relatório em Markdown** (pronto): `health_check.py` consulta o banco e grava o relatório na pasta `reports/`.
2. **Dashboard no Grafana** (pronto): painéis com as mesmas métricas, em `grafana/dashboard.json`.
3. **Simulador de carga** (pronto): `simulador_carga.py` provoca problemas no banco para o dashboard reagir.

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
    ├── simulador_carga.py       simulador de carga, provoca problemas para o dashboard reagir
    ├── docker-compose.yml       Oracle XE, exporter, Prometheus e Grafana
    ├── requirements.txt         dependências Python (oracledb)
    ├── .env.example             valores de conexão usados no laboratório
    ├── .gitignore               arquivos que não vão para o Git
    ├── README.md                este arquivo
    ├── sql/                     as 6 consultas, para rodar à mão no SQL Developer
    ├── exporter/                configuração e métricas do exporter (Fase 2)
    ├── prometheus/              prometheus.yml, coleta as métricas do exporter
    ├── grafana/                 dashboard.json, fonte de dados e alerta provisionados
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

## Simulador de carga

O `simulador_carga.py` provoca problemas reais no Oracle do laboratório para o dashboard reagir. Cada cenário mexe em um painel e, quando termina, deixa o banco limpo.

![Dashboard com o painel Sessões bloqueadas em vermelho](docs/simulador_bloqueio_de_linha.png)

### Preparação (uma vez)

Conectado como `system` no `XEPDB1`:

```sql
CREATE USER ohc_simulator IDENTIFIED BY "abc123"
    DEFAULT TABLESPACE users
    QUOTA UNLIMITED ON users;

GRANT CREATE SESSION TO ohc_simulator;

GRANT CREATE TABLE TO ohc_simulator;

GRANT CREATE PROCEDURE TO ohc_simulator;

CREATE TABLESPACE sim_ts
    DATAFILE '/opt/oracle/oradata/XE/XEPDB1/sim_ts01.dbf' SIZE 10M
    AUTOEXTEND OFF;

ALTER USER ohc_simulator QUOTA UNLIMITED ON sim_ts;
```

A senha é só de laboratório. O `ohc_simulator` é um usuário isolado: só mexe nas próprias tabelas.

### Como rodar

Abra o dashboard no Grafana e rode um cenário:

```
py simulador_carga.py --cenario bloqueio_de_linha --duracao 60
```

`--duracao` é o tempo, em segundos, que o problema fica de pé (padrão: 60). O script lê `DB_DSN`, `SIM_USER` e `SIM_PASSWORD` das variáveis de ambiente. Sem elas, usa os valores do laboratório.

### Cenários

| Cenário | O que faz | Painel que reage |
|---|---|---|
| `bloqueio_de_linha` | Uma sessão segura uma linha sem commit e outra fica esperando | Sessões bloqueadas |
| `sessoes_inativas` | Abre 15 conexões e as deixa paradas | Sessões inativas |
| `objetos_invalidos` | Apaga uma tabela da qual um procedimento depende | Objetos inválidos |
| `crescimento_tablespace` | Enche um tablespace de 10 MB | Uso dos tablespaces |

### Alerta no Grafana

A regra "Sessões bloqueadas" fica em `grafana/provisioning/alerting/sessoes-bloqueadas.yaml` e é carregada sozinha quando o Grafana sobe. Ela consulta `oracledb_ohc_sessions_blocked` a cada 10 segundos e dispara depois de 30 segundos com pelo menos uma sessão bloqueada. Para ver o estado passar de Normal para Pending e Firing, rode o bloqueio por mais tempo:

```
py simulador_carga.py --cenario bloqueio_de_linha --duracao 120
```

Primeiro a regra espera o tempo configurado (Pending), depois dispara (Firing):

![Alerta em Pending](docs/alerta_pending.png)

![Alerta em Firing](docs/alerta_firing.png)

### Outro exemplo

No `crescimento_tablespace`, o tablespace `SIM_TS` sobe de 10% a 100% e volta ao normal quando a tabela é removida.

![Tablespace enchendo e voltando ao normal](docs/simulador_crescimento_tablespace.png)

## Limitações

- O usuário precisa de acesso de leitura às views `V$` e `DBA_`.
- O relatório é uma foto do momento. Não substitui AWR nem ASH.
- O percentual de uso dos tablespaces é calculado sobre o tamanho máximo dos datafiles autoextensíveis (`MAXBYTES`). O limite real também depende do espaço livre em disco.
- A `V$SQL` tem uma linha por cursor filho, então o mesmo `sql_id` pode aparecer mais de uma vez no Top SQL.
