
import os
import json
import asyncio
import discord

from discord.ext import commands
from dotenv import load_dotenv

from vendas_reais import (
    processar_venda,
    testar_venda_historico,
    inicializar_banco
)

from vendas_simuladas import enviar_venda_simulada
from divulgacao import enviar_divulgacao


# ==========================================
# CAMINHOS E CONFIGURAÇÕES
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, ".env"))

TOKEN = os.getenv("DISCORD_TOKEN")

if not TOKEN:
    raise RuntimeError(
        "DISCORD_TOKEN não encontrado no arquivo .env"
    )

CAMINHO_CONFIG = os.path.join(BASE_DIR, "config.json")

with open(CAMINHO_CONFIG, "r", encoding="utf-8") as arquivo:
    CONFIG = json.load(arquivo)


# ==========================================
# DISCORD
# ==========================================

intents = discord.Intents.default()
intents.guilds = True
intents.messages = True
intents.message_content = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents,
    help_command=None
)

bot.config = CONFIG

tarefas_iniciadas = False


# ==========================================
# ROTINA DE VENDAS DEMONSTRATIVAS
# ==========================================

async def rotina_vendas_simuladas():
    await bot.wait_until_ready()

    intervalo = CONFIG.get("intervalo_simuladas_minutos", 60)

    while not bot.is_closed():
        try:
            print(
                f"[SIMULADAS] Próxima demonstração em {intervalo} minutos."
            )

            await asyncio.sleep(intervalo * 60)

            if bot.is_closed():
                break

            await enviar_venda_simulada(bot)

        except asyncio.CancelledError:
            raise

        except Exception as erro:
            print(f"[SIMULADAS] Erro: {erro}")
            await asyncio.sleep(30)


# ==========================================
# ROTINA DE DIVULGAÇÃO
# ==========================================

async def rotina_divulgacao():
    await bot.wait_until_ready()

    if not CONFIG.get("ativar_divulgacao", False):
        print("[DIVULGACAO] Divulgação desativada.")
        return

    intervalo = CONFIG.get("intervalo_divulgacao_minutos", 120)

    while not bot.is_closed():
        try:
            print(
                f"[DIVULGACAO] Próxima divulgação em {intervalo} minutos."
            )

            await asyncio.sleep(intervalo * 60)

            if bot.is_closed():
                break

            await enviar_divulgacao(bot)

        except asyncio.CancelledError:
            raise

        except Exception as erro:
            print(f"[DIVULGACAO] Erro: {erro}")
            await asyncio.sleep(30)


# ==========================================
# INICIALIZAÇÃO
# ==========================================

@bot.event
async def on_ready():
    global tarefas_iniciadas

    print("=============================================")
    print(f"[BOT] Conectado como {bot.user}")
    print(f"[BOT] ID: {bot.user.id}")
    print("=============================================")
    print(
        "[BOT] Message Content Intent:",
        bot.intents.message_content
    )

    if not tarefas_iniciadas:
        tarefas_iniciadas = True

        inicializar_banco()

        bot.loop.create_task(rotina_vendas_simuladas())
        bot.loop.create_task(rotina_divulgacao())

        print("[BOT] Monitoramento de vendas reais ativado.")
        print("[BOT] Rotinas automáticas iniciadas.")


# ==========================================
# RECEBIMENTO DE MENSAGENS
# ==========================================

@bot.event
async def on_message(mensagem):

    if mensagem.author.id == bot.user.id:
        return

    canal_pedidos = int(CONFIG["canal_pedidos"])

    if mensagem.channel.id == canal_pedidos:
        try:
            await processar_venda(mensagem, bot)

        except Exception as erro:
            print(
                f"[VENDAS REAIS] Erro ao processar mensagem: {erro}"
            )

    await bot.process_commands(mensagem)


# ==========================================
# PERMISSÃO DOS COMANDOS
# ==========================================

def administrador():
    async def predicate(ctx):
        return (
            ctx.author.guild_permissions.administrator
            or ctx.author.guild_permissions.manage_guild
        )

    return commands.check(predicate)


# ==========================================
# TESTE DE VENDAS REAIS
# ==========================================

@bot.command(name="testereal")
@administrador()
async def testereal(ctx):

    await ctx.send(
        "🔎 Iniciando leitura do histórico de pedidos..."
    )

    try:
        await testar_venda_historico(bot, limite=1000)

        await ctx.send(
            "✅ Teste do histórico finalizado. "
            "Confira os resultados no terminal."
        )

    except Exception as erro:
        print(f"[TESTEREAL] Erro: {repr(erro)}")

        await ctx.send(
            f"❌ Erro no teste: `{erro}`"
        )


# ==========================================
# DIAGNÓSTICO COMPLETO DA VENDA
# ==========================================

@bot.command(name="diagnosticovenda")
@administrador()
async def diagnosticovenda(ctx):

    ID_CANAL = 1541783356700631071
    ID_MENSAGEM = 1587845579956945000

    print("\n========== DIAGNÓSTICO DA VENDA ==========")

    print(
        "INTENT NO CÓDIGO:",
        bot.intents.message_content
    )

    try:
        canal = bot.get_channel(ID_CANAL)

        if canal is None:
            canal = await bot.fetch_channel(ID_CANAL)

        mensagem = await canal.fetch_message(ID_MENSAGEM)

        print("Canal:", mensagem.channel.id)
        print("Mensagem:", mensagem.id)
        print("Autor:", mensagem.author)
        print("Tipo:", mensagem.type)
        print("Texto normal:", repr(mensagem.content))
        print("Quantidade de embeds:", len(mensagem.embeds))
        print("Quantidade de anexos:", len(mensagem.attachments))
        print("FLAGS:", mensagem.flags)
        print("WEBHOOK ID:", mensagem.webhook_id)
        print("APLICAÇÃO:", mensagem.application_id)

        # COMPONENTES V2
        print("\n========== COMPONENTES V2 ==========")

        print("COMPONENTES:", repr(mensagem.components))

        def analisar_componente(componente, nivel=0):

            espacos = " " * nivel

            print(
                espacos,
                "TIPO:",
                type(componente).__name__
            )

            print(
                espacos,
                "DADOS:",
                repr(componente)
            )

            # Propriedades de texto possíveis
            for propriedade in (
                "content",
                "text",
                "label",
                "placeholder",
                "title",
                "description",
                "url",
                "custom_id"
            ):
                try:
                    valor = getattr(
                        componente,
                        propriedade,
                        None
                    )

                    if valor is not None:
                        print(
                            espacos,
                            f"{propriedade.upper()}:",
                            repr(valor)
                        )

                except Exception as erro:
                    print(
                        espacos,
                        f"Erro lendo {propriedade}:",
                        repr(erro)
                    )

            # Componentes internos
            filhos = getattr(
                componente,
                "children",
                None
            )

            if filhos:
                for filho in filhos:
                    analisar_componente(
                        filho,
                        nivel + 4
                    )

        for componente in mensagem.components:
            analisar_componente(componente)

        print("\n========== FIM DOS COMPONENTES ==========")

        # ANEXOS
        for numero, anexo in enumerate(
            mensagem.attachments,
            start=1
        ):
            print(
                f"ANEXO {numero}:",
                anexo.filename,
                anexo.url
            )

        # EMBEDS
        for numero, embed in enumerate(
            mensagem.embeds,
            start=1
        ):
            print(f"\nEMBED {numero}")
            print("Título:", repr(embed.title))
            print("Descrição:", repr(embed.description))
            print("Autor:", repr(embed.author.name))
            print("Rodapé:", repr(embed.footer.text))

            for campo in embed.fields:
                print(
                    "Campo:",
                    repr(campo.name),
                    "=>",
                    repr(campo.value)
                )

        print("\n========== FIM DO DIAGNÓSTICO ==========\n")

        await ctx.send(
            "✅ Diagnóstico completo realizado. "
            "Confira o terminal."
        )

    except discord.NotFound:
        print("[DIAGNÓSTICO] Mensagem não encontrada.")

        await ctx.send(
            "❌ Mensagem não encontrada."
        )

    except discord.Forbidden:
        print("[DIAGNÓSTICO] Sem permissão para acessar a mensagem.")

        await ctx.send(
            "❌ O bot não tem permissão para acessar essa mensagem."
        )

    except Exception as erro:
        print("[DIAGNÓSTICO] Erro:", repr(erro))

        await ctx.send(
            f"❌ Erro no diagnóstico: `{erro}`"
        )


# ==========================================
# TESTE DE VENDA SIMULADA
# ==========================================

@bot.command(name="testevenda")
@administrador()
async def testevenda(ctx):

    try:
        await enviar_venda_simulada(bot)

        await ctx.send(
            "✅ Teste de venda executado."
        )

    except Exception as erro:
        print(f"[TESTEVENDA] Erro: {repr(erro)}")

        await ctx.send(
            f"❌ Erro no teste: `{erro}`"
        )


# ==========================================
# TESTE DE DIVULGAÇÃO
# ==========================================

@bot.command(name="testedivulgacao")
@administrador()
async def testedivulgacao(ctx):

    try:
        await enviar_divulgacao(bot)

        await ctx.send(
            "✅ Teste de divulgação executado."
        )

    except Exception as erro:
        print(f"[TESTEDIVULGACAO] Erro: {repr(erro)}")

        await ctx.send(
            f"❌ Erro no teste: `{erro}`"
        )


# ==========================================
# ERROS DE COMANDOS
# ==========================================

@bot.event
async def on_command_error(ctx, erro):

    if isinstance(erro, commands.CommandNotFound):
        return

    if isinstance(erro, commands.CheckFailure):
        await ctx.send(
            "❌ Você não tem permissão para usar esse comando."
        )
        return

    print(f"[COMANDO] Erro: {repr(erro)}")

    await ctx.send(
        "❌ Ocorreu um erro ao executar o comando."
    )


# ==========================================
# INICIAR BOT
# ==========================================

bot.run(TOKEN)
