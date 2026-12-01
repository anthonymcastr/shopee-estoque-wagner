"""Configurações lidas do ambiente (.env). Nenhum segredo fica no código."""
import os
from dotenv import load_dotenv

load_dotenv()


def _lista(nome, padrao):
    return [x.strip().upper() for x in os.getenv(nome, padrao).split(",") if x.strip()]


TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

APP_USER = os.getenv("APP_USER", "admin")
APP_PASSWORD = os.getenv("APP_PASSWORD", "")
SECRET_KEY = os.getenv("SECRET_KEY", "")

DB_PATH = os.getenv("DB_PATH", "data/estoque.db")
TIMEZONE = os.getenv("TIMEZONE", "America/Sao_Paulo")

SHELVES = _lista("SHELVES", "A,B,C,D")
LEVELS = int(os.getenv("LEVELS", "4"))
SLOTS = int(os.getenv("SLOTS", "10"))

TAMANHOS = [x.strip() for x in os.getenv("TAMANHOS", "Pequeno,Médio,Grande").split(",") if x.strip()]
BARCODE_REGEX = os.getenv("BARCODE_REGEX", r"^[A-Z0-9]{8,30}$")

LOJA_NOME = os.getenv("LOJA_NOME", "Minha Agência Shopee")
