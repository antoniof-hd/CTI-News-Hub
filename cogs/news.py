import discord
from discord.ext import commands, tasks
from discord.ui import View, Button
import aiohttp
import asyncio
import feedparser
from datetime import datetime, timedelta

from config import FEEDS, CHANNEL_ID, CHECK_INTERVAL_HOURS, ARTICLE_AGE_LIMIT_HOURS, logger
from database import save_article, get_article_count, search_articles, get_recent_articles
from utils import categorize_article, get_emoji_for_article

FEED_TIMEOUT = aiohttp.ClientTimeout(total=15)


class ShowAllNewsView(View):
    """View com botões Sim/Não para exibir notícias coletadas"""

    def __init__(self, cog):
        super().__init__(timeout=60)
        self.cog = cog

    @discord.ui.button(label="Sim", style=discord.ButtonStyle.success, emoji="✅")
    async def yes_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.defer()
        self.stop()
        await self.cog.send_collected_news(interaction.channel)

    @discord.ui.button(label="Não", style=discord.ButtonStyle.danger, emoji="❌")
    async def no_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.edit_message(
            content="Ok, sem problemas! Use `!news` novamente quando quiser verificar.",
            view=None
        )
        self.stop()

    async def on_timeout(self):
        pass


class NewsCog(commands.Cog):
    """Cog para comandos e tarefas de notícias"""

    def __init__(self, bot):
        self.bot = bot
        self.session = None

    def cog_load(self):
        """Inicia a task quando o cog é carregado"""
        self.check_news.start()

    def cog_unload(self):
        """Para a task quando o cog é descarregado"""
        self.check_news.cancel()
        if self.session:
            self.bot.loop.create_task(self.session.close())

    async def get_session(self):
        """Retorna sessão HTTP reutilizável"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=FEED_TIMEOUT)
        return self.session

    async def _fetch_single_feed(self, session, source, feed_url):
        """Busca e processa um único feed de forma assíncrona"""
        articles = []
        try:
            async with session.get(feed_url) as resp:
                if resp.status != 200:
                    logger.error(f"Erro HTTP {resp.status} ao buscar {source}")
                    return articles
                raw = await resp.read()

            feed = feedparser.parse(raw)

            for entry in feed.entries[:5]:
                article_link = entry.link
                article_title = entry.title

                pub_date = entry.get('published_parsed', None)
                if pub_date:
                    pub_date = datetime(*pub_date[:6])
                    pub_date_str = pub_date.strftime('%Y-%m-%d %H:%M:%S')

                    if datetime.now() - pub_date > timedelta(hours=ARTICLE_AGE_LIMIT_HOURS):
                        continue
                else:
                    pub_date_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

                category = categorize_article(article_title)

                if save_article(source, article_title, article_link, pub_date_str, category):
                    articles.append({
                        'source': source,
                        'title': article_title,
                        'link': article_link,
                        'category': category,
                        'emoji': get_emoji_for_article(article_title)
                    })

        except asyncio.TimeoutError:
            logger.warning(f"Timeout ao buscar {source}")
        except Exception as e:
            logger.error(f"Erro ao processar {source}: {e}")

        return articles

    async def _fetch_new_articles(self):
        """Busca novos artigos de todos os feeds em paralelo"""
        session = await self.get_session()

        tasks_list = [
            self._fetch_single_feed(session, source, url)
            for source, url in FEEDS.items()
        ]

        results = await asyncio.gather(*tasks_list)

        new_articles = []
        for articles in results:
            new_articles.extend(articles)

        return new_articles

    @tasks.loop(hours=CHECK_INTERVAL_HOURS)
    async def check_news(self):
        """Verifica novidades em todos os feeds periodicamente"""
        logger.info("Iniciando verificação de notícias...")

        if not CHANNEL_ID:
            logger.error("CHANNEL_ID não configurado!")
            return

        channel = self.bot.get_channel(CHANNEL_ID)
        if not channel:
            logger.error(f"Canal {CHANNEL_ID} não encontrado!")
            return

        new_articles = await self._fetch_new_articles()

        if new_articles:
            logger.info(f"Enviando {len(new_articles)} novas notícias")
            await self.send_news_embed(channel, new_articles)
        else:
            logger.info("Nenhuma notícia nova encontrada")

    @check_news.before_loop
    async def before_check_news(self):
        """Aguarda o bot estar pronto antes de iniciar a task"""
        await self.bot.wait_until_ready()

    async def send_news_embed(self, channel, articles):
        """Envia notícias formatadas em embed"""

        sources = {}
        for article in articles:
            source = article['source']
            if source not in sources:
                sources[source] = []
            sources[source].append(article)

        embed = discord.Embed(
            title="CTI News Hub - Novas Ameaças Detectadas",
            description=f"**{len(articles)}** novas notícias de cybersecurity",
            color=discord.Color.from_rgb(220, 20, 60),
            timestamp=datetime.now()
        )

        field_count = 0
        for source, items in sources.items():
            if field_count >= 25:
                break

            value = ""
            for item in items[:3]:
                emoji = item['emoji']
                title = item['title'][:100]
                link = item['link']
                value += f"{emoji} [{title}]({link})\n"

            embed.add_field(
                name=f"{source}",
                value=value if value else "Nenhuma notícia nova",
                inline=False
            )
            field_count += 1

        embed.set_footer(
            text=f"Total de artigos monitorados: {get_article_count()} | Atualização automática a cada {CHECK_INTERVAL_HOURS}h"
        )

        try:
            await channel.send(embed=embed)
        except discord.HTTPException as e:
            logger.error(f"Erro ao enviar embed: {e}")
            message = "**Novas Notícias de Cybersecurity:**\n\n"
            for article in articles[:10]:
                message += f"{article['emoji']} {article['title']}\n{article['link']}\n\n"
            await channel.send(message)

    async def send_collected_news(self, channel):
        """Envia as notícias já coletadas do banco de dados"""
        articles = get_recent_articles(15)

        if not articles:
            await channel.send("O banco de dados ainda não possui notícias coletadas.")
            return

        embed = discord.Embed(
            title="CTI News Hub - Notícias Coletadas",
            description=f"Exibindo as **{len(articles)}** notícias mais recentes do banco de dados",
            color=discord.Color.from_rgb(0, 128, 255),
            timestamp=datetime.now()
        )

        for source, title, link, published, category in articles:
            emoji = get_emoji_for_article(title)
            pub_display = published if published else "Data indisponível"
            embed.add_field(
                name=f"{emoji} {source}",
                value=f"[{title[:100]}]({link})\n{pub_display}",
                inline=False
            )

        embed.set_footer(
            text=f"Total de artigos no banco: {get_article_count()}"
        )

        try:
            await channel.send(embed=embed)
        except discord.HTTPException as e:
            logger.error(f"Erro ao enviar embed de notícias coletadas: {e}")
            message = "**Notícias Coletadas:**\n\n"
            for source, title, link, published, category in articles[:10]:
                message += f"**{source}** - {title}\n{link}\n\n"
            await channel.send(message)

    @commands.command(name='news', help='Busca notícias manualmente')
    async def manual_check(self, ctx):
        """Comando para verificar notícias manualmente"""
        loading_msg = await ctx.send("Verificando notícias em todas as fontes...")

        new_articles = await self._fetch_new_articles()

        try:
            await loading_msg.delete()
        except discord.HTTPException:
            pass

        if new_articles:
            logger.info(f"Enviando {len(new_articles)} novas notícias")
            await self.send_news_embed(ctx.channel, new_articles)
        else:
            total = get_article_count()
            embed = discord.Embed(
                title="CTI News Hub - Nenhuma Novidade",
                description=(
                    "Nenhuma notícia nova foi encontrada no momento.\n"
                    "Todas as fontes já foram verificadas e estão atualizadas.\n\n"
                    f"**{total}** notícias já coletadas no banco de dados.\n\n"
                    "Deseja ver as notícias já coletadas?"
                ),
                color=discord.Color.from_rgb(255, 165, 0),
                timestamp=datetime.now()
            )
            embed.set_footer(text=f"Atualização automática a cada {CHECK_INTERVAL_HOURS}h")

            view = ShowAllNewsView(self)
            await ctx.send(embed=embed, view=view)

    @commands.command(name='search', help='Busca artigos salvos (ex: !search ransomware)')
    async def search_articles_cmd(self, ctx, *, query: str):
        """Busca artigos no banco de dados"""
        results = search_articles(query)

        if not results:
            await ctx.send(f"Nenhum artigo encontrado para: **{query}**")
            return

        embed = discord.Embed(
            title=f"Resultados para: {query}",
            description=f"Encontrados {len(results)} artigo(s)",
            color=discord.Color.purple()
        )

        for source, title, link, published in results[:5]:
            embed.add_field(
                name=f"{source}",
                value=f"[{title}]({link})\n{published}",
                inline=False
            )

        await ctx.send(embed=embed)


async def setup(bot):
    await bot.add_cog(NewsCog(bot))
