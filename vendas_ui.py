
import discord
from datetime import datetime


LINK_FEEDBACKS = (
    "https://discord.com/channels/"
    "1510067989104427211/1510999972311601394"
)

LINKS_COMPRA = {
    "AUXILIO_ANDROID": "https://discord.com/channels/1510067989104427211/1556911847515496458",
    "AUXILIO_IPHONE": "https://discord.com/channels/1510067989104427211/1573133614672126002",
    "REMOTE_ANDROID": "https://discord.com/channels/1510067989104427211/1583474044920135720",
    "PAINEL_EXTERNAL_ANDROID": "https://discord.com/channels/1510067989104427211/1583474309547163869",
    "REMOTE_IPHONE": "https://discord.com/channels/1510067989104427211/1583474520554082324",
    "PAINEL_EXTERNAL_IPHONE": "https://discord.com/channels/1510067989104427211/1583474824754364599",
    "PAINEL_INTERNAL_EMU": "https://discord.com/channels/1510067989104427211/1586186353492623440",
    "PACK_DE_SENSI": "https://discord.com/channels/1510067989104427211/1510260940527108117",
    "GERADOR_DE_SENSI": "https://discord.com/channels/1510067989104427211/1542104721685221436",
    "BONECO_LENTO_ANDROID": "https://discord.com/channels/1510067989104427211/1559529137734025226",
    "BONECO_LENTO_IPHONE": "https://discord.com/channels/1510067989104427211/1559992044204597399",
    "CONTA_GUEST": "https://discord.com/channels/1510067989104427211/1543919406931910676",
}


def normalizar_nome(nome):
    nome = nome.upper()

    substituicoes = {
        "Á": "A",
        "À": "A",
        "Ã": "A",
        "Â": "A",
        "É": "E",
        "Ê": "E",
        "Í": "I",
        "Ó": "O",
        "Ô": "O",
        "Õ": "O",
        "Ú": "U",
        "Ç": "C",
    }

    for antigo, novo in substituicoes.items():
        nome = nome.replace(antigo, novo)

    return nome


def encontrar_link_compra(produto):
    nome = normalizar_nome(produto)

    if "AUXILIO ANDROID" in nome:
        return LINKS_COMPRA["AUXILIO_ANDROID"]

    if "AUXILIO IPHONE" in nome:
        return LINKS_COMPRA["AUXILIO_IPHONE"]

    if "REMOTE ANDROID" in nome:
        return LINKS_COMPRA["REMOTE_ANDROID"]

    if "REMOTE IPHONE" in nome:
        return LINKS_COMPRA["REMOTE_IPHONE"]

    if "PAINEL EXTERNAL ANDROID" in nome:
        return LINKS_COMPRA["PAINEL_EXTERNAL_ANDROID"]

    if "EXTERNAL IPHONE" in nome:
        return LINKS_COMPRA["PAINEL_EXTERNAL_IPHONE"]

    if "PAINEL INTERNAL EMULADOR" in nome:
        return LINKS_COMPRA["PAINEL_INTERNAL_EMU"]

    if "PACK DE SENSI" in nome:
        return LINKS_COMPRA["PACK_DE_SENSI"]

    if "GERADOR DE SENSI" in nome:
        return LINKS_COMPRA["GERADOR_DE_SENSI"]

    if "BONECO LENTO ANDROID" in nome:
        return LINKS_COMPRA["BONECO_LENTO_ANDROID"]

    if "BONECO LENTO IOS" in nome or "BONECO LENTO IPHONE" in nome:
        return LINKS_COMPRA["BONECO_LENTO_IPHONE"]

    if "CONTAS GUEST" in nome:
        return LINKS_COMPRA["CONTA_GUEST"]

    # Estes produtos não possuem botão de compra.
    if "SENSI ANDROID" in nome:
        return None

    if "SENSI IOS" in nome:
        return None

    if "RESOLUCAO ANDROID" in nome:
        return None

    return None


def formatar_valor(valor):
    return f"R$ {float(valor):.2f}".replace(".", ",")


def formatar_quantidade(quantidade):
    quantidade = int(quantidade)

    if quantidade == 1:
        return "01 unidade"

    return f"{quantidade:02d} unidades"


def criar_embed_venda(
    produto,
    valor,
    quantidade=1,
    pedido=None,
    cliente=None,
    email=None,
    data=None,
    comentario=None,
    avaliacao=5,
    tipo="real"
):
    embed = discord.Embed(
        title="Pedido concluído",
        description=(
            "Uma nova compra foi registrada na "
            "**QZZ COMMUNITY**."
        ),
        color=discord.Color.from_rgb(190, 25, 35)
    )

    embed.add_field(
        name="Produto",
        value=f"**{produto}**",
        inline=False
    )

    embed.add_field(
        name="Valor pago",
        value=f"## {formatar_valor(valor)}",
        inline=False
    )

    embed.add_field(
        name="Quantidade",
        value=formatar_quantidade(quantidade),
        inline=False
    )

    embed.add_field(
        name="Pedido",
        value=f"`{pedido or 'Não informado'}`",
        inline=False
    )

    estrelas = "⭐" * max(0, min(int(avaliacao), 5))

    texto_avaliacao = estrelas or "Sem avaliação"

    if comentario:
        texto_avaliacao += f"\n> {comentario}"

    embed.add_field(
        name="Avaliação",
        value=texto_avaliacao,
        inline=False
    )

    agora = datetime.now().astimezone()

    embed.timestamp = agora

    embed.set_footer(
        text=(
            "QZZ COMMUNITY • Obrigado pela preferência"
        )
    )

    return embed


class BotoesVenda(discord.ui.View):

    def __init__(self, produto):
        super().__init__(timeout=None)

        link_compra = encontrar_link_compra(produto)

        if link_compra:
            self.add_item(
                discord.ui.Button(
                    label="COMPRAR",
                    style=discord.ButtonStyle.link,
                    url=link_compra,
                    emoji="🛒"
                )
            )

        self.add_item(
            discord.ui.Button(
                label="FEEDBACKS",
                style=discord.ButtonStyle.link,
                url=LINK_FEEDBACKS,
                emoji="⭐"
            )
        )


def criar_botoes_venda(produto):
    return BotoesVenda(produto)
