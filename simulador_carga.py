"""Simulador de carga do Oracle Health Check.

Provoca problemas reais no banco do laboratório
para o dashboard do Grafana reagir.
"""

import os
import threading
import time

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


def sessao_que_segura(duracao, linha_travada):
    with conectar() as conexao:
        cursor = conexao.cursor()
        cursor.execute(
            """
            UPDATE sim_bloqueio
            SET valor = 'sessao A'
            WHERE id = 1
            """
        )
        print("Sessao A: segurando a linha, sem commit")
        linha_travada.set()
        time.sleep(duracao)
        conexao.rollback()
        print("Sessao A: liberou a linha")


def sessao_que_espera():
    with conectar() as conexao:
        cursor = conexao.cursor()
        print("Sessao B: tentando atualizar a mesma linha")
        cursor.execute(
            """
            UPDATE sim_bloqueio
            SET valor = 'sessao B'
            WHERE id = 1
            """
        )
        conexao.rollback()
        print("Sessao B: conseguiu, a sessao A liberou")


def bloqueio_de_linha(duracao):
    linha_travada = threading.Event()
    sessao_a = threading.Thread(
        target=sessao_que_segura, args=(duracao, linha_travada)
    )
    sessao_a.start()
    linha_travada.wait(timeout=10)
    sessao_b = threading.Thread(target=sessao_que_espera)
    sessao_b.start()
    sessao_a.join()
    sessao_b.join()


if __name__ == "__main__":
    with conectar() as conexao:
        preparar_tabela(conexao)
    bloqueio_de_linha(60)