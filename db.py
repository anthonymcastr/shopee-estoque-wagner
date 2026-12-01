"""Camada de persistência (SQLite)."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

import config


@contextmanager
def conexao():
    os.makedirs(os.path.dirname(config.DB_PATH) or ".", exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db():
    with conexao() as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS pacotes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT NOT NULL,
                prateleira TEXT NOT NULL,
                nivel INTEGER NOT NULL,
                posicao INTEGER NOT NULL,
                entrada_em TEXT NOT NULL,
                retirada_em TEXT,
                status TEXT NOT NULL DEFAULT 'ARMAZENADO'
            )"""
        )
        # Migração: bancos criados antes do campo de tamanho ganham a coluna
        colunas = [c["name"] for c in con.execute("PRAGMA table_info(pacotes)")]
        if "tamanho" not in colunas:
            con.execute("ALTER TABLE pacotes ADD COLUMN tamanho TEXT NOT NULL DEFAULT 'Não informado'")
        # Impede o mesmo código estar "armazenado" duas vezes ao mesmo tempo
        con.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS ux_codigo_ativo
               ON pacotes(codigo) WHERE status = 'ARMAZENADO'"""
        )


def _agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def registrar_entrada(codigo, prateleira, nivel, posicao, tamanho):
    """Insere o pacote. Levanta ValueError se já estiver armazenado."""
    try:
        with conexao() as con:
            con.execute(
                "INSERT INTO pacotes (codigo, prateleira, nivel, posicao, tamanho, entrada_em) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (codigo, prateleira, nivel, posicao, tamanho, _agora()),
            )
    except sqlite3.IntegrityError:
        raise ValueError("Este código já está armazenado no estoque.")


def buscar_armazenado(codigo):
    with conexao() as con:
        return con.execute(
            "SELECT * FROM pacotes WHERE codigo = ? AND status = 'ARMAZENADO'",
            (codigo,),
        ).fetchone()


def marcar_retirado(pacote_id):
    with conexao() as con:
        con.execute(
            "UPDATE pacotes SET status = 'RETIRADO', retirada_em = ? WHERE id = ?",
            (_agora(), pacote_id),
        )


def listar_armazenados():
    with conexao() as con:
        return con.execute(
            "SELECT * FROM pacotes WHERE status = 'ARMAZENADO' "
            "ORDER BY prateleira, nivel, posicao, entrada_em"
        ).fetchall()
