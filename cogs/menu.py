import discord
from discord.ext import commands
from discord.ui import View, Select, Button, Modal, TextInput
from datetime import datetime, timezone

from config import (
    FEEDS, CHECK_INTERVAL_HOURS, CVE_CHECK_INTERVAL_HOURS,
    CVE_SEVERITY_THRESHOLD, logger
)
from database import (
    get_article_count, search_articles, get_recent_articles,
    get_recent_cves, get_cve_by_id
)
from utils import get_emoji_for_article

LINE = '\u2501' * 34


# ── Modais de texto ──────────────────────────────────────────────

class SearchModal(Modal):
    """Modal para buscar artigos por palavra-chave"""

    def __init__(self, menu_cog):
        super().__init__(title="Buscar Artigos")
        self.menu_cog = menu_cog
        self.query_input = TextInput(
            label="Termo de busca",
            placeholder="Ex: ransomware, vulnerability, phishing...",
            required=True,
            max_length=100
        )
        self.add_item(self.query_input)

    async def on_submit(self, interaction: discord.Interaction):
        query = self.query_input.value
        await interaction.response.defer()

        results = search_articles(query)

        if not results:
            embed = discord.Embed(
                title="\U0001F50D  CTI News Hub - Busca",
                description=(
                    f"{LINE}\n\n"
                    f"Nenhum artigo encontrado para: **{query}**\n\n"
                    "Tente outro termo de busca.\n\n"
                    f"{LINE}"
                ),
                color=discord.Color.from_rgb(255, 165, 0),
                timestamp=datetime.now(timezone.utc)
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            embed.set_footer(text="CTI News Hub v1.0")
            await interaction.followup.send(embed=embed)
        else:
            embed = discord.Embed(
                title=f"\U0001F50D  Resultados para: {query}",
                description=(
                    f"{LINE}\n\n"
                    f"Encontrados **{len(results)}** artigo(s)\n\n"
                    f"{LINE}"
                ),
                color=discord.Color.purple(),
                timestamp=datetime.now(timezone.utc)
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            for source, title, link, published in results[:10]:
                emoji = get_emoji_for_article(title)
                embed.add_field(
                    name=f"{emoji}  {source}",
                    value=f"[{title[:100]}]({link})\n\U0001F4C5 {published}\n\u200b",
                    inline=False
                )
            embed.set_footer(text="CTI News Hub v1.0  |  Busca de artigos")
            await interaction.followup.send(embed=embed)

        await self.menu_cog.send_continue(interaction.channel)


class CveLookupModal(Modal):
    """Modal para buscar CVE por ID"""

    def __init__(self, menu_cog):
        super().__init__(title="Buscar CVE por ID")
        self.menu_cog = menu_cog
        self.cve_input = TextInput(
            label="ID do CVE",
            placeholder="Ex: CVE-2024-1234",
            required=True,
            max_length=20
        )
        self.add_item(self.cve_input)

    async def on_submit(self, interaction: discord.Interaction):
        cve_id = self.cve_input.value.strip().upper()
        if not cve_id.startswith('CVE-'):
            cve_id = f'CVE-{cve_id}'

        await interaction.response.defer()

        # Tenta banco local
        local_cve = get_cve_by_id(cve_id)
        if local_cve:
            cve_data = {
                'cve_id': local_cve[0],
                'description': local_cve[1],
                'cvss_score': local_cve[2],
                'severity': local_cve[3],
                'vendor': local_cve[4],
                'product': local_cve[5],
                'published': local_cve[6]
            }
        else:
            # Tenta API
            cve_cog = interaction.client.get_cog('CveCog')
            cve_data = await cve_cog.fetch_cve_details(cve_id) if cve_cog else None

        if not cve_data:
            embed = discord.Embed(
                title="\U0001F50E  CTI News Hub - CVE",
                description=(
                    f"{LINE}\n\n"
                    f"CVE **{cve_id}** nao encontrado.\n\n"
                    "Verifique o ID e tente novamente.\n\n"
                    f"{LINE}"
                ),
                color=discord.Color.from_rgb(255, 165, 0),
                timestamp=datetime.now(timezone.utc)
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            embed.set_footer(text="CTI News Hub v1.0")
            await interaction.followup.send(embed=embed)
        else:
            cve_cog = interaction.client.get_cog('CveCog')
            if cve_cog:
                await cve_cog.send_cve_alert(interaction.channel, cve_data)

        await self.menu_cog.send_continue(interaction.channel)


# ── Views ────────────────────────────────────────────────────────

class ContinueView(View):
    """Pergunta se quer realizar outra consulta"""

    def __init__(self, menu_cog):
        super().__init__(timeout=120)
        self.menu_cog = menu_cog

    @discord.ui.button(label="Sim, outra consulta", style=discord.ButtonStyle.success, emoji="\u2705")
    async def yes_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.defer()
        self.stop()
        try:
            await interaction.message.delete()
        except discord.HTTPException:
            pass
        await self.menu_cog.send_main_menu(interaction.channel)

    @discord.ui.button(label="Nao, encerrar", style=discord.ButtonStyle.secondary, emoji="\u274C")
    async def no_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.defer()
        self.stop()
        try:
            await interaction.message.delete()
        except discord.HTTPException:
            pass

    async def on_timeout(self):
        pass


class MainMenuSelect(Select):
    """Dropdown com todas as opcoes de consulta"""

    def __init__(self, menu_cog):
        self.menu_cog = menu_cog
        options = [
            discord.SelectOption(
                label="Verificar Noticias",
                value="news",
                description="Busca noticias novas em todas as fontes",
                emoji="\U0001F4F0"
            ),
            discord.SelectOption(
                label="Verificar CVEs Criticos",
                value="checkcves",
                description=f"Verifica novos CVEs criticos (CVSS >= {CVE_SEVERITY_THRESHOLD})",
                emoji="\U0001F6A8"
            ),
            discord.SelectOption(
                label="Buscar Artigos",
                value="search",
                description="Busca artigos salvos por palavra-chave",
                emoji="\U0001F50D"
            ),
            discord.SelectOption(
                label="Buscar CVE por ID",
                value="cve_lookup",
                description="Busca detalhes de um CVE especifico",
                emoji="\U0001F50E"
            ),
            discord.SelectOption(
                label="CVEs Recentes",
                value="cves_list",
                description="Lista ultimos CVEs criticos coletados",
                emoji="\U0001F4CB"
            ),
            discord.SelectOption(
                label="Fontes Monitoradas",
                value="sources",
                description="Lista todas as fontes de noticias",
                emoji="\U0001F4E1"
            ),
            discord.SelectOption(
                label="Estatisticas",
                value="stats",
                description="Estatisticas gerais do bot",
                emoji="\U0001F4CA"
            ),
            discord.SelectOption(
                label="Limpar Mensagens do Bot",
                value="clear",
                description="Remove mensagens do bot neste canal",
                emoji="\U0001F9F9"
            ),
        ]
        super().__init__(
            placeholder="Selecione uma consulta...",
            options=options,
            min_values=1,
            max_values=1
        )

    async def callback(self, interaction: discord.Interaction):
        selected = self.values[0]

        # Modais precisam ser a resposta direta da interacao
        if selected == "search":
            return await interaction.response.send_modal(SearchModal(self.menu_cog))

        if selected == "cve_lookup":
            return await interaction.response.send_modal(CveLookupModal(self.menu_cog))

        await interaction.response.defer()

        if selected == "news":
            await self.menu_cog.handle_news(interaction.channel)
        elif selected == "checkcves":
            await self.menu_cog.handle_checkcves(interaction.channel)
        elif selected == "cves_list":
            await self.menu_cog.handle_cves_list(interaction.channel)
        elif selected == "sources":
            await self.menu_cog.handle_sources(interaction.channel)
        elif selected == "stats":
            await self.menu_cog.handle_stats(interaction.channel)
        elif selected == "clear":
            await self.menu_cog.handle_clear(interaction)
            return

        await self.menu_cog.send_continue(interaction.channel)


class MainMenuView(View):
    """View do menu principal com dropdown"""

    def __init__(self, menu_cog):
        super().__init__(timeout=300)
        self.add_item(MainMenuSelect(menu_cog))


# ── Cog ──────────────────────────────────────────────────────────

class MenuCog(commands.Cog):
    """Cog para menu interativo de consultas"""

    def __init__(self, bot):
        self.bot = bot

    async def send_main_menu(self, channel):
        """Envia o menu principal com dropdown"""
        total = get_article_count()
        embed = discord.Embed(
            title="\U0001F4CB  CTI News Hub - Menu de Consultas",
            description=(
                f"{LINE}\n\n"
                "Selecione uma opcao no menu abaixo\n"
                "para realizar uma consulta.\n\n"
                f"{LINE}"
            ),
            color=discord.Color.from_rgb(0, 128, 255),
            timestamp=datetime.now(timezone.utc)
        )
        embed.add_field(name="\u200b", value="\u200b", inline=False)
        embed.add_field(name="\U0001F4CA  Noticias", value=f"```{total} artigos```", inline=True)
        embed.add_field(name="\U0001F4E1  Fontes", value=f"```{len(FEEDS)} ativas```", inline=True)
        embed.add_field(name="\U0001F6A8  CVEs", value=f"```{len(get_recent_cves(100))} coletados```", inline=True)
        embed.add_field(name="\u200b", value="\u200b", inline=False)
        embed.set_footer(text="CTI News Hub v1.0  |  Selecione uma opcao abaixo")

        view = MainMenuView(self)
        await channel.send(embed=embed, view=view)

    async def send_continue(self, channel):
        """Envia a pergunta de continuacao"""
        embed = discord.Embed(
            title="\U0001F504  Deseja realizar outra consulta?",
            description=(
                f"{LINE}\n\n"
                "Selecione uma opcao abaixo para continuar\n"
                "ou encerrar a sessao de consultas.\n\n"
                f"{LINE}"
            ),
            color=discord.Color.from_rgb(0, 128, 255)
        )
        view = ContinueView(self)
        await channel.send(embed=embed, view=view)

    # ── Handlers de cada opcao ───────────────────────────────────

    async def handle_news(self, channel):
        """Verificar noticias"""
        loading_msg = await channel.send("\U0001F504 Verificando noticias em todas as fontes...")

        news_cog = self.bot.get_cog('NewsCog')
        if not news_cog:
            await loading_msg.delete()
            await channel.send("Erro: modulo de noticias nao carregado.")
            return

        new_articles = await news_cog._fetch_new_articles()

        try:
            await loading_msg.delete()
        except discord.HTTPException:
            pass

        if new_articles:
            await news_cog.send_news_embed(channel, new_articles)
        else:
            total = get_article_count()
            embed = discord.Embed(
                title="\U0001F4F0  CTI News Hub - Nenhuma Novidade",
                description=(
                    f"{LINE}\n\n"
                    "Nenhuma noticia nova encontrada no momento.\n"
                    "Todas as fontes estao atualizadas.\n\n"
                    f"{LINE}"
                ),
                color=discord.Color.from_rgb(255, 165, 0),
                timestamp=datetime.now(timezone.utc)
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            embed.add_field(
                name="\U0001F4CA  Banco de Dados",
                value=f"```{total} noticias coletadas```",
                inline=False
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            embed.set_footer(text="CTI News Hub v1.0  |  Fontes verificadas")
            await channel.send(embed=embed)

            if total > 0:
                await news_cog.send_collected_news(channel)

    async def handle_checkcves(self, channel):
        """Verificar CVEs criticos"""
        loading_msg = await channel.send("\U0001F504 Verificando CVEs criticos...")

        cve_cog = self.bot.get_cog('CveCog')
        if not cve_cog:
            await loading_msg.delete()
            await channel.send("Erro: modulo de CVEs nao carregado.")
            return

        new_cves = await cve_cog._fetch_new_cves()

        try:
            await loading_msg.delete()
        except discord.HTTPException:
            pass

        if new_cves:
            for cve in new_cves:
                await cve_cog.send_cve_alert(channel, cve)
        else:
            total = len(get_recent_cves(100))
            embed = discord.Embed(
                title="\U0001F6A8  CTI News Hub - Nenhum CVE Novo",
                description=(
                    f"{LINE}\n\n"
                    "Nenhum CVE critico novo encontrado no momento.\n"
                    f"Threshold: CVSS >= **{CVE_SEVERITY_THRESHOLD}**\n\n"
                    f"{LINE}"
                ),
                color=discord.Color.from_rgb(255, 165, 0),
                timestamp=datetime.now(timezone.utc)
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            embed.add_field(
                name="\U0001F4CA  Banco de Dados",
                value=f"```{total} CVEs coletados```",
                inline=False
            )
            embed.add_field(name="\u200b", value="\u200b", inline=False)
            embed.set_footer(text="CTI News Hub v1.0  |  Fontes verificadas")
            await channel.send(embed=embed)

            if total > 0:
                await cve_cog.send_collected_cves(channel)

    async def handle_cves_list(self, channel):
        """Listar CVEs recentes"""
        cves = get_recent_cves(10)

        if not cves:
            await channel.send("Nenhum CVE critico registrado ainda.")
            return

        embed = discord.Embed(
            title="\U0001F6A8  Ultimos CVEs Criticos",
            description=(
                f"{LINE}\n\n"
                f"Mostrando os **{len(cves)}** CVEs mais recentes\n"
                f"Threshold: CVSS >= **{CVE_SEVERITY_THRESHOLD}**\n\n"
                f"{LINE}"
            ),
            color=discord.Color.from_rgb(220, 20, 60),
            timestamp=datetime.now(timezone.utc)
        )
        embed.add_field(name="\u200b", value="\u200b", inline=False)

        for cve in cves:
            cve_id, description, cvss_score, severity, vendor, product, published = cve
            nvd_link = f"https://nvd.nist.gov/vuln/detail/{cve_id}"
            embed.add_field(
                name=f"\U0001F534  {cve_id}  |  CVSS {cvss_score}",
                value=f"**{product}** ({vendor})\n[Ver detalhes no NVD]({nvd_link})\n\u200b",
                inline=False
            )

        embed.set_footer(text="CTI News Hub v1.0  |  Selecione 'Buscar CVE por ID' para detalhes")
        await channel.send(embed=embed)

    async def handle_sources(self, channel):
        """Listar fontes monitoradas"""
        embed = discord.Embed(
            title="\U0001F4E1  Fontes Monitoradas",
            description=(
                f"{LINE}\n\n"
                f"Total: **{len(FEEDS)}** fontes ativas\n\n"
                f"{LINE}"
            ),
            color=discord.Color.blue(),
            timestamp=datetime.now(timezone.utc)
        )

        br_names = ['Boletim Sec', 'CaveiraTech', 'Mente Binaria', 'Seginfo', 'CERT-BR']
        sources_br = [s for s in FEEDS if s in br_names]
        sources_int = [s for s in FEEDS if s not in br_names]

        embed.add_field(name="\u200b", value="\u200b", inline=False)
        if sources_br:
            embed.add_field(
                name="\U0001F1E7\U0001F1F7  Brasileiras",
                value="```\n" + "\n".join([f"  \u2022 {s}" for s in sources_br]) + "\n```",
                inline=False
            )
        if sources_int:
            embed.add_field(
                name="\U0001F30D  Internacionais",
                value="```\n" + "\n".join([f"  \u2022 {s}" for s in sources_int]) + "\n```",
                inline=False
            )
        embed.add_field(name="\u200b", value="\u200b", inline=False)
        embed.set_footer(text="CTI News Hub v1.0  |  Fontes de inteligencia")
        await channel.send(embed=embed)

    async def handle_stats(self, channel):
        """Mostrar estatisticas"""
        total_articles = get_article_count()
        total_cves = len(get_recent_cves(100))
        latency = round(self.bot.latency * 1000)

        embed = discord.Embed(
            title="\U0001F4CA Estatisticas do CTI News Hub",
            color=discord.Color.green(),
            timestamp=datetime.now(timezone.utc)
        )

        embed.add_field(name="Artigos Coletados", value=str(total_articles), inline=True)
        embed.add_field(name="CVEs Coletados", value=str(total_cves), inline=True)
        embed.add_field(name="Fontes Ativas", value=str(len(FEEDS)), inline=True)
        embed.add_field(name="Intervalo News", value=f"{CHECK_INTERVAL_HOURS}h", inline=True)
        embed.add_field(name="Intervalo CVEs", value=f"{CVE_CHECK_INTERVAL_HOURS}h", inline=True)
        embed.add_field(name="Latencia", value=f"{latency}ms", inline=True)

        await channel.send(embed=embed)

    async def handle_clear(self, interaction):
        """Limpar mensagens do bot"""
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.channel.send(
                "Voce nao tem permissao para usar esta opcao. Necessario: **Gerenciar Mensagens**."
            )
            await self.send_continue(interaction.channel)
            return

        status_msg = await interaction.channel.send("\U0001F9F9 Limpando mensagens do bot...")

        deleted = 0
        async for message in interaction.channel.history(limit=100):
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

        await self.send_continue(interaction.channel)

    # ── Comando de entrada ───────────────────────────────────────

    @commands.command(name='menu', help='Abre o menu interativo de consultas')
    async def menu_command(self, ctx):
        """Abre o menu interativo"""
        await self.send_main_menu(ctx.channel)


async def setup(bot):
    await bot.add_cog(MenuCog(bot))
