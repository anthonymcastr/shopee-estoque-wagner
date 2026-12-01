"""Envio de notificações via Telegram Bot API, com retry e tratamento de erros."""
import logging
import time

import requests

import config

log = logging.getLogger("notifier")


def enviar_telegram(texto, tentativas=3):
    """Retorna True se entregue. Nunca levanta exceção: falha vira log."""
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        log.error("Telegram não configurado (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID).")
        return False

    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    corpo = {"chat_id": config.TELEGRAM_CHAT_ID, "text": texto, "parse_mode": "HTML"}

    for n in range(1, tentativas + 1):
        try:
            r = requests.post(url, json=corpo, timeout=10)
            if r.status_code == 200:
                return True
            # 4xx (exceto 429) = erro de configuração/payload: repetir não adianta
            if 400 <= r.status_code < 500 and r.status_code != 429:
                log.error("Telegram recusou (HTTP %s): %s", r.status_code, r.text[:200])
                return False
            log.warning("Telegram HTTP %s (tentativa %s/%s)", r.status_code, n, tentativas)
        except requests.RequestException as e:
            log.warning("Falha de rede no Telegram (tentativa %s/%s): %s", n, tentativas, e)
        if n < tentativas:
            time.sleep(n)  # backoff simples: 1s, 2s

    log.error("Notificação não entregue após %s tentativas.", tentativas)
    return False
