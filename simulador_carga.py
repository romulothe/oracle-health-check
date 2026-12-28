"""Simulador de carga do Oracle Health Check.

Provoca problemas reais no banco do laboratório
para o dashboard do Grafana reagir.
"""

import os

import oracledb

DSN = os.getenv("DB_DSN", "localhost:1523/XEPDB1")
USUARIO = os.getenv("SIM_USER", "ohc_simulator")
SENHA = os.getenv("SIM_PASSWORD", "abc123")


def conectar():
    return oracledb.connect(user=USUARIO, password=SENHA, dsn=DSN)


def preparar_tabela(conexao):
    cursor = conexao.cursor()
    cursor.execute(
        """
        SELECT
            COUNT(*)

        FROM
            user_tables

        WHERE
            table_name = 'SIM_BLOQUEIO'
        """
    )
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            """
            CREATE TABLE sim_bloqueio (
                id NUMBER PRIMARY KEY,
                valor VARCHAR2(20)
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO sim_bloqueio (id, valor)
            VALUES (1, 'original')
            """
        )
        conexao.commit()


if __name__ == "__main__":
    with conectar() as conexao:
        preparar_tabela(conexao)
        print("Tabela sim_bloqueio pronta.")