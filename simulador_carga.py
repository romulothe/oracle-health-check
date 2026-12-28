"""Simulador de carga do Oracle Health Check.

Provoca problemas reais no banco do laboratório
para o dashboard do Grafana reagir.
"""

import argparse
import os
import threading
import time

import oracledb

DSN = os.getenv("DB_DSN", "localhost:1523/XEPDB1")
USUARIO = os.getenv("SIM_USER", "ohc_simulator")
SENHA = os.getenv("SIM_PASSWORD", "abc123")
QUANTIDADE_SESSOES = 15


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
    with conectar() as conexao:
        preparar_tabela(conexao)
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


def sessoes_inativas(duracao):
    conexoes = []
    try:
        for _ in range(QUANTIDADE_SESSOES):
            conexao = conectar()
            conexoes.append(conexao)
            cursor = conexao.cursor()
            cursor.execute(
                """
                SELECT
                    1
                    
                FROM
                    dual
                """
            )
        print(f"{len(conexoes)} sessoes abertas e paradas")
        time.sleep(duracao)
    finally:
        for conexao in conexoes:
            conexao.close()
        print("Sessoes encerradas")


def tabela_existe(cursor, nome):
    cursor.execute(
        """
        SELECT
            COUNT(*)

        FROM
            user_tables

        WHERE
            table_name = :nome
        """,
        nome=nome,
    )
    return cursor.fetchone()[0] > 0


def objetos_invalidos(duracao):
    with conectar() as conexao:
        cursor = conexao.cursor()
        if not tabela_existe(cursor, "SIM_DEPENDENCIA"):
            cursor.execute("CREATE TABLE sim_dependencia (id NUMBER)")
        cursor.execute(
            """
            CREATE OR REPLACE PROCEDURE sim_procedimento AS
                total NUMBER;
            BEGIN
                SELECT
                    COUNT(*)

                INTO total

                FROM
                    sim_dependencia;
            END;
            """
        )
        try:
            cursor.execute("DROP TABLE sim_dependencia PURGE")
            print("Tabela removida: sim_procedimento ficou invalido")
            time.sleep(duracao)
        finally:
            cursor.execute("CREATE TABLE sim_dependencia (id NUMBER)")
            cursor.execute("ALTER PROCEDURE sim_procedimento COMPILE")
            print("Tabela recriada e procedimento recompilado")


def crescimento_tablespace(duracao):
    with conectar() as conexao:
        cursor = conexao.cursor()
        if not tabela_existe(cursor, "SIM_ESPACO"):
            cursor.execute(
                """
                CREATE TABLE sim_espaco (
                    id NUMBER,
                    dados VARCHAR2(2000)
                )
                TABLESPACE sim_ts
                """
            )
        try:
            linhas = 0
            try:
                while True:
                    cursor.execute(
                        """
                        INSERT INTO sim_espaco (id, dados)
                        VALUES (:id, RPAD('x', 2000, 'x'))
                        """,
                        id=linhas + 1,
                    )
                    linhas += 1
            except oracledb.DatabaseError as erro:
                detalhe = erro.args[0]
                if detalhe.code != 1653:
                    raise
                print(f"Tablespace cheio com {linhas} linhas")
            conexao.commit()
            time.sleep(duracao)
        finally:
            cursor.execute("DROP TABLE sim_espaco PURGE")
            print("Tabela removida: espaco liberado")


CENARIOS = {
    "bloqueio_de_linha": bloqueio_de_linha,
    "sessoes_inativas": sessoes_inativas,
    "objetos_invalidos": objetos_invalidos,
    "crescimento_tablespace": crescimento_tablespace,
}


def ler_argumentos():
    parser = argparse.ArgumentParser(
        description="Simulador de carga do Oracle Health Check."
    )
    parser.add_argument(
        "--cenario",
        choices=CENARIOS,
        required=True,
        help="cenario a executar",
    )
    parser.add_argument(
        "--duracao",
        type=int,
        default=60,
        help="duracao em segundos (padrao: 60)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = ler_argumentos()
    CENARIOS[args.cenario](args.duracao)