import discord
from discord.ext import commands
from datetime import datetime, timezone

from config import FEEDS, CHECK_INTERVAL_HOURS
from database import get_article_count


class StatsCog(commands.Cog):
    """Cog para comandos de estatísticas e informações"""

    def __init__(self, bot):
        self.bot = bot

    @commands.command(name='help', help='Mostra informacoes de ajuda')
    async def help_command(self, ctx):
        """Exibe painel de ajuda"""
        embed = discord.Embed(
            title="\U0001F4CB CTI News Hub - Ajuda",
            description=(
                "Use `!menu` para abrir o painel interativo\n"
                "com todas as opcoes de consulta.\n\n"
                "**Comandos rapidos disponiveis:**"
            ),
            color=discord.Color.from_rgb(0, 128, 255),
            timestamp=datetime.now(timezone.utc)
        )

        embed.add_field(
            name="\U0001F3AE Principal",
            value="`!menu` — Painel interativo de consultas",
            inline=False
        )

        embed.add_field(
            name="\U0001F527 Atalhos",
            value=(
                "`!news` — Verificar noticias\n"
                "`!checkcves` — Verificar CVEs\n"
                "`!search <termo>` — Buscar artigos\n"
                "`!cve <ID>` — Buscar CVE\n"
                "`!clear [n]` — Limpar mensagens do bot\n"
                "`!ping` — Latencia"
            ),
            inline=False
        )

        embed.set_footer(text="CTI News Hub v1.0 | Recomendado: !menu")
        await ctx.send(embed=embed)

    @commands.command(name='sources', help='Lista todas as fontes monitoradas')
    async def list_sources(self, ctx):
        """Lista todas as fontes configuradas"""
        embed = discord.Embed(
            title="Fontes Monitoradas",
            description=f"Total: {len(FEEDS)} fontes",
            color=discord.Color.blue()
        )

        sources_br = []
        sources_int = []

        br_sources = ['Boletim Sec', 'CaveiraTech', 'Mente Binária', 'Seginfo', 'CERT-BR']

        for source in FEEDS.keys():
            if source in br_sources:
                sources_br.append(source)
            else:
                sources_int.append(source)

        if sources_br:
            embed.add_field(
                name="Fontes Brasileiras",
                value="\n".join([f"* {s}" for s in sources_br]),
                inline=False
            )

        if sources_int:
            embed.add_field(
                name="Fontes Internacionais",
                value="\n".join([f"* {s}" for s in sources_int]),
                inline=False
            )

        await ctx.send(embed=embed)

    @commands.command(name='stats', help='Estatísticas do bot')
    async def stats(self, ctx):
        """Mostra estatísticas do bot"""
        total_articles = get_article_count()

        embed = discord.Embed(
            title="Estatísticas do CTI News Hub",
            color=discord.Color.green(),
            timestamp=datetime.now()
        )

        embed.add_field(name="Total de Artigos", value=str(total_articles), inline=True)
        embed.add_field(name="Fontes Ativas", value=str(len(FEEDS)), inline=True)
        embed.add_field(name="Intervalo", value=f"{CHECK_INTERVAL_HOURS} horas", inline=True)

        await ctx.send(embed=embed)

    @commands.command(name='ping', help='Verifica latência do bot')
    async def ping(self, ctx):
        """Verifica latência do bot"""
        latency = round(self.bot.latency * 1000)
        await ctx.send(f"Pong! Latência: **{latency}ms**")

    @commands.command(name='clear', help='Limpa mensagens do bot (ex: !clear 50)')
    @commands.has_permissions(manage_messages=True)
    async def clear_bot_messages(self, ctx, limit: int = 100):
        """Remove mensagens enviadas pelo bot no canal"""
        limit = min(limit, 500)

        status_msg = await ctx.send(f"\U0001F9F9 Limpando mensagens do bot...")

        deleted = 0
        async for message in ctx.channel.history(limit=limit):
            if message.author == self.bot.user and message.id != status_msg.id:
                try:
                    await message.delete()
                    deleted += 1
                except discord.HTTPException:
                    pass

        try:
            await status_msg.edit(content=f"\u2705 **{deleted}** mensagens do bot foram removidas.")
            await status_msg.delete(delay=5)
        except discord.HTTPException:
            pass

        # Deleta o comando do usuário também
        try:
            await ctx.message.delete()
        except discord.HTTPException:
            pass

    @clear_bot_messages.error
    async def clear_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("Você não tem permissão para usar este comando. Necessário: **Gerenciar Mensagens**.")


async def setup(bot):
    await bot.add_cog(StatsCog(bot))
