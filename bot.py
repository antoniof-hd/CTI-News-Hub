import discord
from discord.ext import commands
import asyncio
import signal
from datetime import datetime, timezone

from config import TOKEN, CHANNEL_ID, FEEDS, CHECK_INTERVAL_HOURS, CVE_CHECK_INTERVAL_HOURS, logger
from database import init_db, get_article_count

BOT_NAME = "CTI News Hub"

# Configuração do bot
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)


LINE = '━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━'


async def send_startup_embed(channel):
    """Envia embed de inicialização no canal"""
    embed = discord.Embed(
        title=f"\U0001F504  {BOT_NAME} - Inicializando...",
        description=(
            f"{LINE}\n\n"
            "\U0001F4E1  O sistema esta sendo carregado.\n"
            "Aguarde enquanto os modulos sao inicializados...\n\n"
            f"{LINE}"
        ),
        color=discord.Color.from_rgb(255, 165, 0),
        timestamp=datetime.now(timezone.utc)
    )
    embed.add_field(name="\u200b", value="\u200b", inline=False)
    embed.add_field(name="\U0001F4E1  Fontes RSS", value=f"```{len(FEEDS)} feeds```", inline=True)
    embed.add_field(name="\U0001F552  News", value=f"```A cada {CHECK_INTERVAL_HOURS}h```", inline=True)
    embed.add_field(name="\U0001F6E1\uFE0F  CVEs", value=f"```A cada {CVE_CHECK_INTERVAL_HOURS}h```", inline=True)
    embed.add_field(name="\u200b", value="\u200b", inline=False)
    embed.set_footer(text=f"{BOT_NAME} v1.0  |  Carregando sistemas...")
    return await channel.send(embed=embed)


async def send_ready_embed(channel):
    """Envia embed de bot 100% operacional"""
    total_articles = get_article_count()
    embed = discord.Embed(
        title=f"\u2705  {BOT_NAME} - Operacional",
        description=(
            f"{LINE}\n\n"
            "Todos os sistemas foram carregados com sucesso!\n"
            "O monitoramento de ameacas esta **ativo**.\n\n"
            f"{LINE}"
        ),
        color=discord.Color.from_rgb(0, 200, 0),
        timestamp=datetime.now(timezone.utc)
    )
    embed.add_field(name="\u200b", value="\u200b", inline=False)
    embed.add_field(name="\U0001F4CA  Noticias", value=f"```{total_articles} artigos```", inline=True)
    embed.add_field(name="\U0001F4E1  Fontes", value=f"```{len(FEEDS)} ativas```", inline=True)
    embed.add_field(name="\U0001F552  Status", value="```Online```", inline=True)
    embed.add_field(name="\u200b", value="\u200b", inline=False)
    embed.add_field(
        name="\U0001F4CB  Como usar",
        value=(
            "O menu interativo sera exibido automaticamente abaixo.\n"
            "Voce tambem pode digitar `!menu` a qualquer momento."
        ),
        inline=False
    )
    embed.add_field(name="\u200b", value="\u200b", inline=False)
    embed.set_footer(text=f"{BOT_NAME} v1.0  |  Monitoramento ativo")
    await channel.send(embed=embed)


async def clear_bot_messages(channel):
    """Limpa todas as mensagens do bot no canal"""
    deleted = 0
    async for message in channel.history(limit=200):
        if message.author == bot.user:
            try:
                await message.delete()
                deleted += 1
            except discord.HTTPException:
                pass
    return deleted


async def send_shutdown_embed(channel):
    """Envia embed de desligamento"""
    embed = discord.Embed(
        title=f"\U0001F534  {BOT_NAME} - Desligando...",
        description=(
            f"{LINE}\n\n"
            "O sistema esta sendo encerrado.\n"
            "O monitoramento de ameacas sera pausado\n"
            "ate o proximo inicio.\n\n"
            f"{LINE}"
        ),
        color=discord.Color.from_rgb(220, 20, 60),
        timestamp=datetime.now(timezone.utc)
    )
    embed.add_field(name="\u200b", value="\u200b", inline=False)
    embed.set_footer(text=f"{BOT_NAME} v1.0  |  Ate logo!")
    await channel.send(embed=embed)


@bot.event
async def on_ready():
    """Evento executado quando o bot inicia"""
    logger.info(f'{BOT_NAME} está online como {bot.user}!')
    logger.info(f'Monitorando {len(FEEDS)} fontes de notícias')

    # Inicializa banco de dados
    init_db()

    # Define status do bot
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="Cyber Threats"
        )
    )

    # Envia mensagens de startup no canal
    if CHANNEL_ID:
        channel = bot.get_channel(CHANNEL_ID)
        if channel:
            # Limpa mensagens antigas do bot
            await clear_bot_messages(channel)

            # Mostra embed de inicializacao
            startup_msg = await send_startup_embed(channel)
            await asyncio.sleep(2)

            # Deleta o embed de inicializacao
            try:
                await startup_msg.delete()
            except discord.HTTPException:
                pass

            # Mostra embed operacional
            await send_ready_embed(channel)
            await asyncio.sleep(3)

            # Abre o menu automaticamente
            menu_cog = bot.get_cog('MenuCog')
            if menu_cog:
                await menu_cog.send_main_menu(channel)


@bot.event
async def on_command_error(ctx, error):
    """Tratamento de erros de comandos"""
    if isinstance(error, commands.CommandNotFound):
        await ctx.send("Comando nao encontrado. Use `!menu` para abrir o painel de consultas.")
    else:
        logger.error(f"Erro no comando: {error}")
        await ctx.send(f"Ocorreu um erro: {str(error)}")


async def load_extensions():
    """Carrega todos os cogs"""
    extensions = [
        'cogs.news',
        'cogs.stats',
        'cogs.cve',
        'cogs.menu'
    ]
    for extension in extensions:
        try:
            await bot.load_extension(extension)
            logger.info(f"Cog carregado: {extension}")
        except Exception as e:
            logger.error(f"Erro ao carregar {extension}: {e}")


async def shutdown():
    """Procedimento de desligamento gracioso"""
    logger.info(f"{BOT_NAME} desligando...")

    if CHANNEL_ID:
        channel = bot.get_channel(CHANNEL_ID)
        if channel:
            # Limpa todas as mensagens do bot antes de desligar
            await clear_bot_messages(channel)
            await send_shutdown_embed(channel)
            await asyncio.sleep(1)

    await bot.close()


async def main():
    """Função principal"""
    if not TOKEN:
        logger.error("Token não encontrado! Configure o arquivo .env")
        return

    if not CHANNEL_ID:
        logger.error("CHANNEL_ID não encontrado ou inválido! Configure o arquivo .env")
        return

    async with bot:
        # Registra handler para SIGINT/SIGTERM
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.ensure_future(shutdown()))

        await load_extensions()
        await bot.start(TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info(f"{BOT_NAME} encerrado pelo usuário")
    except Exception as e:
        logger.error(f"Erro ao iniciar o bot: {e}")
