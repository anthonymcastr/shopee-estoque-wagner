"""Controle de estoque de prateleiras para agência Shopee.

Gatilhos: leitura do código de barras (entrada) e informe do código pelo cliente (retirada).
Saída: registro no SQLite + notificação no Telegram com data/hora de entrada e posição.
"""
import hashlib
import hmac
import html
import logging
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import Flask, Response, flash, jsonify, redirect, render_template, request, url_for

import config
import db
import notifier

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

if not config.APP_PASSWORD or not config.SECRET_KEY:
    raise SystemExit("Defina APP_PASSWORD e SECRET_KEY no .env (veja .env.example).")

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
db.init_db()
TZ = ZoneInfo(config.TIMEZONE)
REGEX = re.compile(config.BARCODE_REGEX)


@app.context_processor
def dados_globais():
    return {"loja_nome": config.LOJA_NOME}


# ---------- Autenticação (HTTP Basic) ----------
def _igual(a, b):
    return hmac.compare_digest(hashlib.sha256(a.encode()).digest(), hashlib.sha256(b.encode()).digest())


@app.before_request
def exigir_login():
    if request.endpoint in ("health", "static"):
        return None
    a = request.authorization
    if a and _igual(a.username or "", config.APP_USER) and _igual(a.password or "", config.APP_PASSWORD):
        return None
    return Response("Login necessário", 401, {"WWW-Authenticate": 'Basic realm="Estoque"'})


# ---------- Regras / transformação de dados ----------
def normalizar_codigo(bruto):
    codigo = (bruto or "").strip().upper()
    if not REGEX.match(codigo):
        raise ValueError("Código inválido. Verifique a leitura do código de barras.")
    return codigo


def _local(iso):
    return datetime.fromisoformat(iso).astimezone(TZ)


def _tempo_armazenado(iso):
    delta = datetime.now(timezone.utc) - datetime.fromisoformat(iso)
    dias, resto = divmod(int(delta.total_seconds()), 86400)
    horas = resto // 3600
    return f"{dias} dia(s) e {horas} h"


def montar_payload(p):
    """Transforma a linha do banco no JSON usado na tela, na API e na mensagem."""
    return {
        "codigo": p["codigo"],
        "posicao": f"Sequência {p['prateleira']} · Nível {p['nivel']} · Prateleira {p['posicao']}",
        "tamanho": p["tamanho"],
        "entrada_em": _local(p["entrada_em"]).strftime("%d/%m/%Y %H:%M"),
        "tempo_armazenado": _tempo_armazenado(p["entrada_em"]),
    }


def montar_mensagem(titulo, payload, mostrar_tempo=False):
    """Texto formatado (HTML do Telegram) usado nas notificações de entrada e saída."""
    linhas = [
        f"<b>{titulo}</b>",
        f"Código: <code>{html.escape(payload['codigo'])}</code>",
        f"📍 {html.escape(payload['posicao'])}",
        f"📏 Tamanho: {html.escape(payload['tamanho'])}",
        f"🕒 Entrou em: {payload['entrada_em']}",
    ]
    if mostrar_tempo:
        linhas.append(f"⏳ Armazenado há: {payload['tempo_armazenado']}")
    return "\n".join(linhas)


def processar_retirada(bruto):
    codigo = normalizar_codigo(bruto)
    pacote = db.buscar_armazenado(codigo)
    if pacote is None:
        raise LookupError("Pacote não encontrado no estoque (já retirado ou nunca registrado).")

    payload = montar_payload(pacote)
    texto = montar_mensagem("📤 Retirada de pacote", payload, mostrar_tempo=True)
    payload["notificado"] = notifier.enviar_telegram(texto)
    db.marcar_retirado(pacote["id"])  # a retirada é registrada mesmo se o Telegram falhar
    log.info("Retirada %s | notificado=%s", codigo, payload["notificado"])
    return payload


# ---------- Rotas ----------
@app.route("/health")
def health():
    return {"status": "ok"}


@app.route("/")
def inicio():
    return redirect(url_for("entrada"))


@app.route("/entrada", methods=["GET", "POST"])
def entrada():
    sel = {"prateleira": config.SHELVES[0], "nivel": 1, "posicao": 1}
    if request.method == "POST":
        try:
            sel = {
                "prateleira": request.form.get("prateleira", "").upper(),
                "nivel": int(request.form.get("nivel", 0)),
                "posicao": int(request.form.get("posicao", 0)),
                "tamanho": request.form.get("tamanho", ""),
            }
            if sel["tamanho"] not in config.TAMANHOS:
                raise ValueError("Selecione o tamanho do pacote.")
            if sel["prateleira"] not in config.SHELVES:
                raise ValueError("Sequência inválida")
            if not (1 <= sel["nivel"] <= config.LEVELS and 1 <= sel["posicao"] <= config.SLOTS):
                raise ValueError("Nível ou prateleira fora do limite configurado.")
            codigo = normalizar_codigo(request.form.get("codigo"))
            db.registrar_entrada(codigo, **sel)
            payload = montar_payload(db.buscar_armazenado(codigo))
            enviado = notifier.enviar_telegram(montar_mensagem("📥 Entrada de pacote", payload))
            log.info("Entrada %s | notificado=%s", codigo, enviado)
            aviso = "" if enviado else " (⚠️ Telegram falhou, mas o pacote foi registrado)"
            flash(f"✅ {codigo} guardado em {payload['posicao']}{aviso}", "ok")
        except ValueError as e:
            flash(f"⚠️ {e}", "erro")
        # O tamanho não é repetido de propósito: cada pacote exige uma escolha consciente
        return redirect(url_for("entrada", **{k: v for k, v in sel.items() if k != "tamanho"}))
    sel = {
        "prateleira": request.args.get("prateleira", sel["prateleira"]),
        "nivel": request.args.get("nivel", 1, type=int),
        "posicao": request.args.get("posicao", 1, type=int),
    }
    return render_template("entrada.html", sel=sel, cfg=config)


@app.route("/retirada", methods=["GET", "POST"])
def retirada():
    resultado = None
    if request.method == "POST":
        try:
            resultado = processar_retirada(request.form.get("codigo"))
        except (ValueError, LookupError) as e:
            flash(f"⚠️ {e}", "erro")
    return render_template("retirada.html", r=resultado)


@app.route("/estoque")
def estoque():
    itens = [
        {**montar_payload(p), "id": p["id"]} for p in db.listar_armazenados()
    ]
    # Botões de filtro: tamanhos configurados + "Não informado" só se houver pacotes antigos
    tamanhos = list(config.TAMANHOS)
    if any(i["tamanho"] not in tamanhos for i in itens):
        tamanhos += sorted({i["tamanho"] for i in itens} - set(tamanhos))
    contagem = {t: sum(1 for i in itens if i["tamanho"] == t) for t in tamanhos}
    return render_template("estoque.html", itens=itens, tamanhos=tamanhos, contagem=contagem)


@app.route("/api/retirada", methods=["POST"])
def api_retirada():
    """Webhook: POST {"codigo": "..."} (com Basic Auth) dispara a retirada."""
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict) or "codigo" not in dados:
        return jsonify(erro="JSON inválido. Envie {\"codigo\": \"...\"}"), 400
    try:
        return jsonify(processar_retirada(dados["codigo"]))
    except ValueError as e:
        return jsonify(erro=str(e)), 422
    except LookupError as e:
        return jsonify(erro=str(e)), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
