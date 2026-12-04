# 📦 Controle de Estoque de Prateleiras – Agência Shopee

Sistema de automação para pontos de coleta/agências Shopee. Lê o código de barras do pacote, registra **prateleira, nível, posição e tamanho**, e avisa no Telegram tanto na **entrada** quanto na **retirada**, com data/hora e localização exata do pacote.

> Projeto final da disciplina **Automação e Programabilidade em Redes** (UniSenac Pelotas) · Em uso real em uma agência Shopee.

---

## 1. Sobre o Projeto e Problema Resolvido

Em uma agência Shopee, quando o cliente chega para retirar um pacote, é preciso procurá-lo manualmente entre dezenas ou centenas de volumes. Isso causa:

- **Demora** no atendimento;
- **Risco de erro** (entregar o pacote ao cliente errado);
- **Falta de controle** sobre pacotes parados há muitos dias e sobre o espaço disponível.

**Ganho prático:** o operador escaneia o pacote na chegada, escolhe onde guardou e qual o tamanho. Na retirada, informa o código e recebe imediatamente a localização exata, a data/hora de entrada e o tempo armazenado. A tela de estoque permite filtrar por tamanho, código ou posição.

## 2. Arquitetura e Fluxo de Funcionamento

```mermaid
flowchart LR
  A[Leitor de código de barras] -->|Gatilho 1: entrada| B[Flask: validação e transformação]
  D[Cliente informa o código] -->|Gatilho 2: retirada ou POST /api/retirada| B
  B <-->|consulta e grava| C[(SQLite)]
  B -->|JSON formatado| E[Telegram Bot API]
  E --> F[Celular do operador]
```

| Etapa | O que acontece |
|---|---|
| **Gatilho** | Leitura do código (entrada) ou informe do código pelo cliente (retirada, pela tela ou pelo webhook `POST /api/retirada`). |
| **Processamento** | Normalização e validação do código (regex), checagem de duplicidade, validação de prateleira/nível/posição/tamanho, transformação do registro em JSON com fuso horário local e cálculo do tempo armazenado. |
| **Saída** | Registro no SQLite + mensagem formatada no Telegram + atualização da tela. |

**Resiliência:** se o Telegram estiver fora do ar, a operação é registrada mesmo assim e o operador é avisado na tela.

## 3. Tecnologias e APIs Utilizadas

- **Linguagem:** Python 3.12
- **Bibliotecas:** Flask (servidor web/API), Requests (HTTP), python-dotenv (variáveis de ambiente), Gunicorn (produção)
- **Banco de dados:** SQLite
- **Integração externa:** Telegram Bot API (HTTPS/REST)
- **Formatos e protocolos:** JSON, HTTP, HTTP Basic Auth
- **Infraestrutura:** Docker / Docker Compose (opcional)
- **Front-end:** HTML, CSS e JavaScript puro (sem frameworks)

### Requisitos técnicos da disciplina

| # | Requisito | Onde está no projeto |
|---|---|---|
| 1 | Motor de automação | Python + Flask (`app.py`) |
| 2 | Múltiplas integrações | SQLite (`db.py`) + Telegram Bot API (`notifier.py`) |
| 3 | Manipulação de dados estruturados | Validação por regex, listas permitidas, geração do payload JSON (`montar_payload`) |
| 4 | Autenticação e credenciais | Token e senhas no `.env`; login HTTP Basic com comparação segura (`hmac.compare_digest`) |
| 5 | Gatilho e saída concreta | Leitura do código / webhook → registro + notificação no Telegram |
| 6 | Tratamento de erros | `try/except`, timeout de 10 s, 3 tentativas com espera crescente, validação de `status_code` (`notifier.py`) |

## 4. Pré-requisitos e Como Executar

**Pré-requisitos:** Python 3.12+, uma conta no Telegram e (opcional) um leitor de código de barras USB. Leitores USB comuns funcionam como teclado: digitam o código e enviam Enter, sem necessidade de driver.

```bash
# 1. Clonar
git clone https://github.com/SEU_USUARIO/shopee-estoque.git
cd shopee-estoque

# 2. Configurar variáveis de ambiente
cp .env.example .env          # no Windows: copy .env.example .env
# edite o .env com seus dados (veja abaixo)

# 3. Instalar dependências
python -m pip install -r requirements.txt

# 4. Executar
python app.py                 # abre em http://localhost:5000
```

**Com Docker:** `docker compose up -d --build`

### Configurando o Telegram
1. No Telegram, converse com **@BotFather**, envie `/newbot` e copie o **token**.
2. Abra a conversa com o seu bot novo e envie uma mensagem (isso autoriza o bot a te escrever).
3. Acesse `https://api.telegram.org/bot<SEU_TOKEN>/getUpdates` e copie o número em `"chat":{"id": ...}`.
4. Coloque ambos no `.env`.

### Variáveis de ambiente (`.env`)

| Variável | Descrição |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Token do bot criado no @BotFather |
| `TELEGRAM_CHAT_ID` | Seu ID de chat no Telegram |
| `APP_USER` / `APP_PASSWORD` | Login do painel web |
| `SECRET_KEY` | Chave aleatória (`python -c "import secrets; print(secrets.token_hex(32))"`) |
| `LOJA_NOME` | Nome exibido no topo do site |
| `SHELVES`, `LEVELS`, `SLOTS` | Prateleiras, níveis por prateleira e posições por nível |
| `TAMANHOS` | Tamanhos de pacote disponíveis (padrão: Pequeno, Médio, Grande) |
| `BARCODE_REGEX` | Formato aceito para os códigos de barras |
| `TIMEZONE` | Fuso horário (padrão: America/Sao_Paulo) |

### Como usar
- **`/entrada`**: escolha prateleira, nível e posição, selecione o tamanho e escaneie o código.
- **`/retirada`**: digite ou escaneie o código informado pelo cliente.
- **`/estoque`**: lista de pacotes armazenados, com filtro por tamanho e busca.
- **Webhook:**
  ```bash
  curl -u admin:SENHA -H "Content-Type: application/json" \
       -d '{"codigo":"BR1234567890123"}' http://localhost:5000/api/retirada
  ```

### Personalização visual
Coloque a logo em `static/logo.png` e uma foto de fundo em `static/fundo.jpg`. Ambas são opcionais.

### Segurança
- Credenciais **nunca** ficam no código: o `.env` está no `.gitignore`.
- Consultas SQL parametrizadas (sem concatenação de texto).
- Comparação de senha em tempo constante.
- Os dados do usuário exibidos nas mensagens do Telegram são escapados (`html.escape`).
- A autenticação Basic não criptografa o tráfego: para uso fora da rede local, coloque o sistema atrás de HTTPS.

## 5. Demonstração (Resultados)

| Entrada de pacote | Retirada pelo cliente |
|---|---|
| ![Tela de entrada](docs/entrada.png) | ![Tela de retirada](docs/retirada.png) |

| Estoque com filtro por tamanho | Notificação no Telegram |
|---|---|
| ![Estoque](docs/estoque.png) | ![Telegram](docs/telegram.png) |

Exemplo de mensagem recebida na retirada:

```
📤 Retirada de pacote
Código: BR1234567890123
📍 Prateleira B · Nível 2 · Posição 3
📏 Tamanho: Grande
🕒 Entrou em: 30/11/2026 23:14
⏳ Armazenado há: 2 dia(s) e 4 h
```

## 6. Melhorias Futuras (Roadmap)

1. **Identificação do tamanho por foto**, usando uma API de IA com visão: o sistema sugere o tamanho e o operador confirma.
2. **Alerta diário automático** (agendamento/cron) com pacotes parados há mais de X dias.
3. **Integração com n8n** para enviar também por WhatsApp/e-mail e exportar relatórios para Google Sheets.

---
Desenvolvido por **Anthony Castro** & **Christiano Ferraz**.
