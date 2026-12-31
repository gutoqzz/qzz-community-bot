
import random

import discord

from vendas_ui import (
    criar_embed_venda,
    criar_botoes_venda,
)


async def enviar_venda_simulada(
    bot,
    canal_destino=None,
    teste=False,
):
    # Carrega os produtos configurados
    produtos = bot.config.get("produtos", [])

    produtos_validos = [
        produto
        for produto in produtos
        if produto.get("nome")
        and produto.get("preco") is not None
    ]

    if not produtos_validos:
        print("[SIMULADAS] Nenhum produto válido encontrado.")
        return False

    # Seleciona um produto aleatório
    produto = random.choice(produtos_validos)

    nome = produto["nome"]
    preco = produto["preco"]

    # Define o canal de destino
    if canal_destino is None:
        canal_destino = bot.config.get("canal_vendas")

    if not canal_destino:
        print("[SIMULADAS] Canal de vendas não configurado.")
        return False

    try:
        canal = (
            bot.get_channel(int(canal_destino))
            or await bot.fetch_channel(int(canal_destino))
        )

        # Cria o embed da demonstração
        embed = criar_embed_venda(
            produto=nome,
            valor=preco,
            quantidade=1,
            tipo="simulada",
        )

        # Cria os botões
        botoes = criar_botoes_venda(nome)

        # Publica no canal
        await canal.send(
            embed=embed,
            view=botoes,
        )

        tipo = "TESTE" if teste else "AUTOMÁTICA"

        print(
            f"[SIMULADAS] {tipo} enviada: "
            f"{nome} | R$ {preco}"
        )

        return True

    except discord.Forbidden:
        print(
            "[SIMULADAS] O bot não tem permissão "
            "para enviar mensagens nesse canal."
        )
        return False

    except discord.NotFound:
        print(
            "[SIMULADAS] O canal configurado não foi encontrado."
        )
        return False

    except discord.HTTPException as erro:
        print(
            f"[SIMULADAS] Erro ao enviar mensagem: {erro}"
        )
        return False

    except (ValueError, TypeError) as erro:
        print(
            f"[SIMULADAS] Configuração inválida: {erro}"
        )
        return False
