
import os
import re
import sqlite3
import unicodedata
from datetime import datetime

import discord

from vendas_ui import (
    criar_embed_venda,
    criar_botoes_venda,
)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BANCO = os.path.join(BASE_DIR, "database.db")


# ============================================================
# BANCO DE DADOS
# ============================================================

def conectar_banco():
    return sqlite3.connect(BANCO)


def inicializar_banco():
    with conectar_banco() as conn:
        cursor = conn.cursor()

        def verificar_tabela(nome, colunas_obrigatorias):
            cursor.execute(
                f"PRAGMA table_info({nome})"
            )

            existentes = {
                linha[1]
                for linha in cursor.fetchall()
            }

            if existentes and not set(
                colunas_obrigatorias
            ).issubset(existentes):

                backup = f"{nome}_backup_anterior"

                cursor.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type='table' AND name=?
                    """,
                    (backup,)
                )

                if cursor.fetchone():
                    backup = f"{backup}_2"

                print(
                    f"[BANCO] Estrutura antiga encontrada: "
                    f"{nome}. Backup: {backup}"
                )

                cursor.execute(
                    f"ALTER TABLE {nome} RENAME TO {backup}"
                )

        verificar_tabela(
            "pagamentos_pendentes",
            [
                "cliente_id",
                "pedido",
                "email",
                "itens",
                "total",
                "data",
                "canal_id",
                "mensagem_id",
            ],
        )

        verificar_tabela(
            "entregas_pendentes",
            [
                "cliente_id",
                "pedido",
                "produto",
                "quantidade",
                "preco",
                "mensagem_id",
            ],
        )

        verificar_tabela(
            "vendas_publicadas",
            [
                "cliente_id",
                "publicada_em",
            ],
        )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mensagens_processadas (
                message_id TEXT PRIMARY KEY
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pagamentos_pendentes (
                cliente_id TEXT PRIMARY KEY,
                pedido TEXT,
                email TEXT,
                itens TEXT,
                total TEXT,
                data TEXT,
                canal_id TEXT,
                mensagem_id TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entregas_pendentes (
                cliente_id TEXT PRIMARY KEY,
                pedido TEXT,
                produto TEXT,
                quantidade TEXT,
                preco TEXT,
                mensagem_id TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vendas_publicadas (
                cliente_id TEXT PRIMARY KEY,
                publicada_em TEXT
            )
        """)

        conn.commit()

    print("[BANCO] Banco de dados inicializado.")


# ============================================================
# EXTRAÇÃO DE TEXTO
# ============================================================

def extrair_componentes(componentes):
    textos = []

    for componente in componentes:
        conteudo = getattr(
            componente,
            "content",
            None
        )

        if conteudo:
            textos.append(str(conteudo))

        filhos = getattr(
            componente,
            "children",
            None
        )

        if filhos:
            textos.extend(
                extrair_componentes(filhos)
            )

    return textos


def obter_texto(message):
    partes = []

    if message.content:
        partes.append(message.content)

    if message.components:
        partes.extend(
            extrair_componentes(message.components)
        )

    for embed in message.embeds:
        if embed.title:
            partes.append(embed.title)

        if embed.description:
            partes.append(embed.description)

        for field in embed.fields:
            partes.append(field.name)
            partes.append(field.value)

    return "\n".join(partes)


def normalizar(texto):
    texto = unicodedata.normalize(
        "NFKD",
        texto
    )

    return "".join(
        caractere
        for caractere in texto
        if not unicodedata.combining(caractere)
    ).lower()


def limpar_marcacao(texto):
    texto = re.sub(
        r"<@!?(\d+)>",
        r"\1",
        texto
    )

    texto = re.sub(
        r"<#(\d+)>",
        r"\1",
        texto
    )

    texto = texto.replace("**", "")
    texto = texto.replace("`", "")

    return texto.strip()


def extrair(texto, padrao, flags=re.IGNORECASE):
    resultado = re.search(
        padrao,
        texto,
        flags
    )

    if resultado:
        return limpar_marcacao(
            resultado.group(1)
        )

    return None


def extrair_cliente(texto):
    resultado = re.search(
        r"<@!?(\d+)>",
        texto
    )

    if resultado:
        return resultado.group(1)

    resultado = re.search(
        r"(?:cliente|usuario)\s*:\s*(\d{15,22})",
        texto,
        re.IGNORECASE
    )

    if resultado:
        return resultado.group(1)

    return None


def extrair_quantidade(texto):
    if not texto:
        return 1

    resultado = re.search(
        r"(\d+)",
        texto
    )

    if resultado:
        return max(1, int(resultado.group(1)))

    return 1


def extrair_valor(texto):
    if not texto:
        return 0.0

    numeros = re.findall(
        r"\d+(?:[.,]\d{1,2})?",
        texto.replace(".", "").replace(",", ".")
        if texto.count(",") == 1
        else texto
    )

    if not numeros:
        return 0.0

    try:
        return float(numeros[-1])
    except (ValueError, TypeError):
        return 0.0


# ============================================================
# IDENTIFICAÇÃO DE PAGAMENTO
# ============================================================

def extrair_pagamento(message):
    texto = obter_texto(message)

    texto_normalizado = normalizar(texto)

    if "pagamento aprovado" not in texto_normalizado:
        return None

    cliente_id = extrair_cliente(texto)

    if not cliente_id:
        print(
            f"[VENDAS] Pagamento {message.id} "
            "sem identificação do cliente."
        )
        return None

    pedido = extrair(
        texto,
        r"pedido\s*\**\s*#?([a-zA-Z0-9-]+)"
    )

    email = extrair(
        texto,
        r"email\s*:\s*([^\s]+)"
    )

    itens = extrair(
        texto,
        r"itens\s*:\s*(.+)"
    )

    total = extrair(
        texto,
        r"total\s*:\s*(.+)"
    )

    data = extrair(
        texto,
        r"data\s*:\s*(.+)"
    )

    return {
        "cliente_id": cliente_id,
        "pedido": pedido or "Não informado",
        "email": email or "Não informado",
        "itens": itens or "1",
        "total": total or "0",
        "data": data or datetime.now().strftime(
            "%d/%m/%Y %H:%M"
        ),
        "canal_id": str(message.channel.id),
        "mensagem_id": str(message.id),
    }


# ============================================================
# IDENTIFICAÇÃO DE ENTREGA
# ============================================================

def extrair_entrega(message):
    texto = obter_texto(message)

    texto_normalizado = normalizar(texto)

    if "pedido" not in texto_normalizado:
        return None

    if (
        "entregue com sucesso" not in texto_normalizado
        and "compra aprovada" not in texto_normalizado
    ):
        return None

    cliente_id = extrair_cliente(texto)

    if not cliente_id:
        return None

    pedido = extrair(
        texto,
        r"(?:pedido|compra)\s*\**\s*#?([a-zA-Z0-9-]+)"
    )

    produto = extrair(
        texto,
        r"produto\s*:\s*(.+)"
    )

    quantidade = extrair(
        texto,
        r"quantidade\s*:\s*(.+)"
    )

    preco = extrair(
        texto,
        r"(?:preco|preço)\s*:\s*(.+)"
    )

    return {
        "cliente_id": cliente_id,
        "pedido": pedido or "Não informado",
        "produto": produto or "Produto não identificado",
        "quantidade": quantidade or "1",
        "preco": preco or "0",
        "mensagem_id": str(message.id),
    }


# ============================================================
# SALVAR DADOS
# ============================================================

def salvar_pagamento(dados):
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO pagamentos_pendentes (
                cliente_id,
                pedido,
                email,
                itens,
                total,
                data,
                canal_id,
                mensagem_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            dados["cliente_id"],
            dados["pedido"],
            dados["email"],
            dados["itens"],
            dados["total"],
            dados["data"],
            dados["canal_id"],
            dados["mensagem_id"],
        ))

        conn.commit()


def salvar_entrega(dados):
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO entregas_pendentes (
                cliente_id,
                pedido,
                produto,
                quantidade,
                preco,
                mensagem_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            dados["cliente_id"],
            dados["pedido"],
            dados["produto"],
            dados["quantidade"],
            dados["preco"],
            dados["mensagem_id"],
        ))

        conn.commit()


def mensagem_ja_processada(message_id):
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT 1
            FROM mensagens_processadas
            WHERE message_id = ?
            """,
            (str(message_id),)
        )

        return cursor.fetchone() is not None


def marcar_processada(message_id):
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR IGNORE INTO mensagens_processadas (
                message_id
            )
            VALUES (?)
        """, (str(message_id),))

        conn.commit()


# ============================================================
# PUBLICAR VENDA REAL COM O MESMO VISUAL DAS SIMULADAS
# ============================================================

async def publicar_venda(bot, cliente_id):
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT pedido, email, itens, total, data
            FROM pagamentos_pendentes
            WHERE cliente_id = ?
        """, (str(cliente_id),))

        pagamento = cursor.fetchone()

        cursor.execute("""
            SELECT pedido, produto, quantidade, preco
            FROM entregas_pendentes
            WHERE cliente_id = ?
        """, (str(cliente_id),))

        entrega = cursor.fetchone()

        cursor.execute("""
            SELECT 1
            FROM vendas_publicadas
            WHERE cliente_id = ?
        """, (str(cliente_id),))

        ja_publicada = cursor.fetchone()

    if not pagamento or not entrega:
        print(
            f"[VENDAS] Aguardando pagamento ou entrega "
            f"do cliente {cliente_id}."
        )
        return False

    if ja_publicada:
        print(
            f"[VENDAS] Venda do cliente {cliente_id} "
            "já publicada."
        )
        return False

    (
        pedido,
        email,
        itens,
        total,
        data,
    ) = pagamento

    (
        pedido_entrega,
        produto,
        quantidade,
        preco,
    ) = entrega

    canal_id = bot.config.get("canal_vendas")

    if not canal_id:
        print(
            "[VENDAS] canal_vendas não configurado."
        )
        return False

    try:
        canal = (
            bot.get_channel(int(canal_id))
            or await bot.fetch_channel(int(canal_id))
        )

        valor = extrair_valor(total)

        quantidade_final = extrair_quantidade(
            quantidade or itens
        )

        pedido_final = (
            pedido
            if pedido and pedido != "Não informado"
            else pedido_entrega
        )

        # Utiliza exatamente a mesma função visual
        # das vendas simuladas.
        embed = criar_embed_venda(
            produto=produto,
            valor=valor,
            quantidade=quantidade_final,
            pedido=pedido_final,
            cliente=cliente_id,
            email=email,
            data=data,
            tipo="real",
        )

        # Utiliza exatamente os mesmos botões.
        botoes = criar_botoes_venda(produto)

        await canal.send(
            embed=embed,
            view=botoes,
        )

        with conectar_banco() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO vendas_publicadas (
                    cliente_id,
                    publicada_em
                )
                VALUES (?, ?)
            """, (
                str(cliente_id),
                datetime.now().isoformat()
            ))

            conn.commit()

        print(
            f"[VENDAS] Venda REAL publicada: "
            f"{produto} | R$ {valor:.2f} | "
            f"Cliente: {cliente_id}"
        )

        return True

    except discord.Forbidden:
        print(
            "[VENDAS] Sem permissão para publicar "
            "no canal de vendas."
        )
        return False

    except discord.NotFound:
        print(
            "[VENDAS] Canal de vendas não encontrado."
        )
        return False

    except discord.HTTPException as erro:
        print(
            f"[VENDAS] Erro ao publicar venda: {erro}"
        )
        return False

    except Exception as erro:
        print(
            f"[VENDAS] Erro inesperado: {repr(erro)}"
        )
        return False


# ============================================================
# PROCESSAR MENSAGENS NOVAS
# ============================================================

async def processar_venda(message, bot):
    if mensagem_ja_processada(message.id):
        return

    pagamento = extrair_pagamento(message)

    if pagamento:
        salvar_pagamento(pagamento)
        marcar_processada(message.id)

        print(
            f"[VENDAS] Pagamento identificado. "
            f"Cliente: {pagamento['cliente_id']}"
        )

        await publicar_venda(
            bot,
            pagamento["cliente_id"]
        )

        return

    entrega = extrair_entrega(message)

    if entrega:
        salvar_entrega(entrega)
        marcar_processada(message.id)

        print(
            f"[VENDAS] Entrega identificada. "
            f"Cliente: {entrega['cliente_id']}"
        )

        await publicar_venda(
            bot,
            entrega["cliente_id"]
        )

        return


# ============================================================
# TESTAR HISTÓRICO
# ============================================================

async def testar_venda_historico(bot, limite=1000):
    canal_id = bot.config.get("canal_pedidos")

    if not canal_id:
        print(
            "[TESTEREAL] canal_pedidos não configurado."
        )
        return

    try:
        canal = (
            bot.get_channel(int(canal_id))
            or await bot.fetch_channel(int(canal_id))
        )

        print(
            "\n========== TESTE DE HISTÓRICO =========="
        )

        quantidade = 0

        async for message in canal.history(
            limit=limite,
            oldest_first=True
        ):
            if mensagem_ja_processada(message.id):
                continue

            await processar_venda(
                message,
                bot
            )

            quantidade += 1

        print(
            f"[TESTEREAL] Histórico analisado. "
            f"Mensagens verificadas: {quantidade}."
        )

    except discord.Forbidden:
        print(
            "[TESTEREAL] Sem permissão para ler "
            "o histórico do canal."
        )

    except discord.NotFound:
        print(
            "[TESTEREAL] Canal de pedidos não encontrado."
        )

    except Exception as erro:
        print(
            f"[TESTEREAL] Erro: {repr(erro)}"
        )


# ============================================================
# COMPATIBILIDADE
# ============================================================

def extrair_campo(texto, campo):
    return extrair(
        texto,
        rf"{re.escape(campo)}\s*:\s*(.+)"
    )


def ja_processada(message_id):
    return mensagem_ja_processada(message_id)


def inicializar():
    inicializar_banco()


def marcar_processada(message_id):
    with conectar_banco() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR IGNORE INTO mensagens_processadas (
                message_id
            )
            VALUES (?)
        """, (str(message_id),))

        conn.commit()
