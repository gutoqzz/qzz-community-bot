
import asyncio
import json
import os
import time

import discord


ARQUIVO_ESTADO = os.path.join(
    os.path.dirname(__file__),
    "divulgacao_estado.json",
)

MENSAGEM_PADRAO = (
    "**ENTREGA 100% AUTOMATICA, PAGOU? = RECEBEU** "
    "<:emoji_5:1541835344641785906> "
    "<:emoji_7:1541837597767245905>\n\n"
    "||@everyone @here||"
)

_lock_divulgacao = asyncio.Lock()


# ============================================================
# ESTADO DAS DIVULGAÇÕES
# ============================================================

def ler_estado():
    if not os.path.exists(ARQUIVO_ESTADO):
        return {
            "ultimo_envio": 0,
            "canais": {},
        }

    try:
        with open(ARQUIVO_ESTADO, "r", encoding="utf-8") as arquivo:
            estado = json.load(arquivo)

        if not isinstance(estado, dict):
            estado = {}

        estado.setdefault("ultimo_envio", 0)
        estado.setdefault("canais", {})

        if not isinstance(estado["canais"], dict):
            estado["canais"] = {}

        return estado

    except (OSError, ValueError, TypeError):
        print("[DIVULGACAO] Não foi possível ler o estado salvo.")

        return {
            "ultimo_envio": 0,
            "canais": {},
        }


def salvar_estado(estado):
    temporario = ARQUIVO_ESTADO + ".tmp"

    try:
        with open(temporario, "w", encoding="utf-8") as arquivo:
            json.dump(
                estado,
                arquivo,
                ensure_ascii=False,
                indent=4,
            )

        os.replace(temporario, ARQUIVO_ESTADO)

    except OSError as erro:
        print(f"[DIVULGACAO] Erro ao salvar estado: {erro}")


def ler_ultimo_envio():
    estado = ler_estado()

    try:
        return float(estado.get("ultimo_envio", 0))
    except (ValueError, TypeError):
        return None


def salvar_ultimo_envio():
    estado = ler_estado()
    estado["ultimo_envio"] = time.time()
    salvar_estado(estado)


def segundos_ate_proximo_envio(intervalo_minutos):
    ultimo_envio = ler_ultimo_envio()

    if not ultimo_envio:
        return 0

    intervalo = int(intervalo_minutos) * 60
    restante = (ultimo_envio + intervalo) - time.time()

    return max(0, restante)


# ============================================================
# LOCALIZAR DIVULGAÇÃO ANTERIOR
# ============================================================

async def localizar_mensagem_anterior(canal, bot, mensagem):
    """
    Procura uma divulgação anterior enviada pelo próprio bot.
    Usado quando ainda não existe ID salvo no arquivo de estado.
    """

    try:
        async for msg in canal.history(limit=100):
            if msg.author.id != bot.user.id:
                continue

            if msg.content == mensagem:
                return msg.id

    except discord.Forbidden:
        print(
            f"[DIVULGACAO] Sem permissão para consultar "
            f"o histórico do canal {canal.id}."
        )

    except discord.HTTPException as erro:
        print(
            f"[DIVULGACAO] Erro ao consultar histórico "
            f"do canal {canal.id}: {erro}"
        )

    return None


# ============================================================
# APAGAR DIVULGAÇÕES ANTIGAS
# ============================================================

async def apagar_mensagens_antigas(canal, ids):
    pendentes = []

    for mensagem_id in ids:
        try:
            mensagem = await canal.fetch_message(int(mensagem_id))
            await mensagem.delete()

            print(
                f"[DIVULGACAO] Mensagem anterior apagada "
                f"no canal {canal.id}: {mensagem_id}"
            )

        except discord.NotFound:
            # Já foi apagada. Não precisa tentar novamente.
            print(
                f"[DIVULGACAO] Mensagem {mensagem_id} "
                f"já não existe no canal {canal.id}."
            )

        except discord.Forbidden:
            pendentes.append(str(mensagem_id))

            print(
                f"[DIVULGACAO] Sem permissão para apagar "
                f"a mensagem {mensagem_id} no canal {canal.id}."
            )

        except (ValueError, TypeError):
            print(
                f"[DIVULGACAO] ID de mensagem inválido: "
                f"{mensagem_id}"
            )

        except discord.HTTPException as erro:
            pendentes.append(str(mensagem_id))

            print(
                f"[DIVULGACAO] Erro ao apagar mensagem "
                f"{mensagem_id}: {erro}"
            )

    return pendentes


# ============================================================
# ENVIAR DIVULGAÇÃO
# ============================================================

async def enviar_divulgacao(bot):
    async with _lock_divulgacao:

        config = bot.config
        canais = config.get("canais_divulgacao", [])

        if not canais:
            print("[DIVULGACAO] Nenhum canal configurado.")
            return False

        mensagens = config.get("mensagens_divulgacao", [])

        mensagem = (
            mensagens[0]
            if mensagens
            else MENSAGEM_PADRAO
        )

        permitir_mencoes = config.get(
            "ativar_mencoes",
            False
        )

        mencoes = discord.AllowedMentions(
            everyone=permitir_mencoes,
            users=False,
            roles=False,
        )

        estado = ler_estado()
        estado.setdefault("canais", {})

        enviados = 0
        erros = 0
        apagadas = 0

        print(
            f"[DIVULGACAO] Enviando para "
            f"{len(canais)} canais."
        )

        for canal_id in canais:

            try:
                canal = await bot.fetch_channel(int(canal_id))
                chave_canal = str(canal.id)

                dados_canal = estado["canais"].get(
                    chave_canal,
                    {}
                )

                if not isinstance(dados_canal, dict):
                    dados_canal = {}

                mensagem_anterior_id = dados_canal.get(
                    "mensagem_id"
                )

                pendentes = dados_canal.get(
                    "pendentes_exclusao",
                    []
                )

                if not isinstance(pendentes, list):
                    pendentes = []

                # Se ainda não existe ID salvo, procura
                # a divulgação anterior do próprio bot.
                if not mensagem_anterior_id:
                    mensagem_anterior_id = (
                        await localizar_mensagem_anterior(
                            canal,
                            bot,
                            mensagem,
                        )
                    )

                # Envia primeiro a nova divulgação.
                nova_mensagem = await canal.send(
                    mensagem,
                    allowed_mentions=mencoes,
                )

                enviados += 1

                print(
                    f"[DIVULGACAO] Nova mensagem enviada "
                    f"no canal {canal_id}: {nova_mensagem.id}"
                )

                # Guarda a mensagem nova e as antigas
                # que ainda precisam ser apagadas.
                ids_para_apagar = list(pendentes)

                if mensagem_anterior_id:
                    ids_para_apagar.append(
                        str(mensagem_anterior_id)
                    )

                # Remove IDs repetidos.
                ids_para_apagar = list(
                    dict.fromkeys(
                        str(mid)
                        for mid in ids_para_apagar
                        if str(mid) != str(nova_mensagem.id)
                    )
                )

                estado["canais"][chave_canal] = {
                    "mensagem_id": str(nova_mensagem.id),
                    "pendentes_exclusao": ids_para_apagar,
                }

                estado["ultimo_envio"] = time.time()

                # Salva antes de tentar apagar a anterior.
                salvar_estado(estado)

                # Agora apaga as divulgações anteriores.
                pendentes_restantes = (
                    await apagar_mensagens_antigas(
                        canal,
                        ids_para_apagar,
                    )
                )

                apagadas += (
                    len(ids_para_apagar)
                    - len(pendentes_restantes)
                )

                # Mantém apenas as que não puderam ser apagadas.
                estado["canais"][chave_canal][
                    "pendentes_exclusao"
                ] = pendentes_restantes

                salvar_estado(estado)

            except discord.Forbidden:
                erros += 1

                print(
                    f"[DIVULGACAO] Sem permissão "
                    f"no canal {canal_id}."
                )

            except discord.NotFound:
                erros += 1

                print(
                    f"[DIVULGACAO] Canal não encontrado: "
                    f"{canal_id}"
                )

            except (ValueError, TypeError):
                erros += 1

                print(
                    f"[DIVULGACAO] ID inválido: {canal_id}"
                )

            except discord.HTTPException as erro:
                erros += 1

                print(
                    f"[DIVULGACAO] Erro em {canal_id}: {erro}"
                )

            except Exception as erro:
                erros += 1

                print(
                    f"[DIVULGACAO] Erro inesperado "
                    f"no canal {canal_id}: {repr(erro)}"
                )

            await asyncio.sleep(3)

        print(
            f"[DIVULGACAO] Finalizado. "
            f"Enviados: {enviados} | "
            f"Apagados: {apagadas} | "
            f"Erros: {erros}"
        )

        return enviados > 0
