import discord
from discord.ext import commands, tasks
from discord.ui import View, Button
import aiohttp
from datetime import datetime, timedelta, timezone

from config import (
    CHANNEL_ID, CVE_CHECK_INTERVAL_HOURS, CVE_SEVERITY_THRESHOLD,
    NVD_API_URL, NVD_API_KEY, logger
)
from database import save_cve, cve_exists, get_recent_cves, get_cve_by_id


class ShowAllCvesView(View):
    """View com botões Sim/Não para exibir CVEs já coletados"""

    def __init__(self, cog):
        super().__init__(timeout=60)
        self.cog = cog

    @discord.ui.button(label="Sim", style=discord.ButtonStyle.success, emoji="✅")
    async def yes_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.defer()
        self.stop()
        await self.cog.send_collected_cves(interaction.channel)

    @discord.ui.button(label="Não", style=discord.ButtonStyle.danger, emoji="❌")
    async def no_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.edit_message(
            content="Ok, sem problemas! Use `!checkcves` novamente quando quiser verificar.",
            view=None
        )
        self.stop()

    async def on_timeout(self):
        pass


class CveCog(commands.Cog):
    """Cog para monitoramento de CVEs críticos"""

    def __init__(self, bot):
        self.bot = bot
        self.session = None

    def cog_load(self):
        """Inicia a task quando o cog é carregado"""
        self.check_cves.start()

    def cog_unload(self):
        """Para a task e fecha sessão quando o cog é descarregado"""
        self.check_cves.cancel()
        if self.session:
            self.bot.loop.create_task(self.session.close())

    async def get_session(self):
        """Retorna sessão HTTP reutilizável"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20)
            )
        return self.session

    async def _fetch_new_cves(self):
        """Busca CVEs críticos e salva os novos. Retorna lista de novos CVEs."""
        new_cves = []

        try:
            cves = await self.fetch_critical_cves()

            for cve in cves:
                cve_id = cve.get('cve_id')
                if not cve_exists(cve_id):
                    if save_cve(
                        cve_id=cve_id,
                        description=cve.get('description'),
                        cvss_score=cve.get('cvss_score'),
                        severity=cve.get('severity'),
                        vendor=cve.get('vendor'),
                        product=cve.get('product'),
                        published=cve.get('published')
                    ):
                        new_cves.append(cve)

        except Exception as e:
            logger.error(f"Erro ao verificar CVEs: {e}")

        return new_cves

    @tasks.loop(hours=CVE_CHECK_INTERVAL_HOURS)
    async def check_cves(self):
        """Verifica CVEs críticos periodicamente"""
        logger.info("Iniciando verificação de CVEs críticos...")

        if not CHANNEL_ID:
            logger.error("CHANNEL_ID não configurado!")
            return

        channel = self.bot.get_channel(CHANNEL_ID)
        if not channel:
            logger.error(f"Canal {CHANNEL_ID} não encontrado!")
            return

        new_cves = await self._fetch_new_cves()

        if new_cves:
            logger.info(f"Enviando {len(new_cves)} novos CVEs críticos")
            for cve in new_cves:
                await self.send_cve_alert(channel, cve)
        else:
            logger.info("Nenhum CVE crítico novo encontrado")

    @check_cves.before_loop
    async def before_check_cves(self):
        """Aguarda o bot estar pronto antes de iniciar a task"""
        await self.bot.wait_until_ready()

    async def fetch_critical_cves(self):
        """Busca CVEs críticos da API do NVD"""
        session = await self.get_session()

        # Calcula data de início (últimas 24 horas)
        end_date = datetime.now(timezone.utc)
        start_date = end_date - timedelta(hours=24)

        params = {
            'cvssV3Severity': 'CRITICAL',
            'pubStartDate': start_date.strftime('%Y-%m-%dT%H:%M:%S.000'),
            'pubEndDate': end_date.strftime('%Y-%m-%dT%H:%M:%S.000'),
            'resultsPerPage': 20
        }

        headers = {'Accept': 'application/json'}
        if NVD_API_KEY:
            headers['apiKey'] = NVD_API_KEY

        try:
            async with session.get(NVD_API_URL, params=params, headers=headers) as resp:
                if resp.status != 200:
                    logger.error(f"Erro na API do NVD: {resp.status}")
                    return []

                data = await resp.json()
                return self.parse_cve_response(data)

        except aiohttp.ClientError as e:
            logger.error(f"Erro de conexão com NVD: {e}")
            return []

    def parse_cve_response(self, data):
        """Parseia resposta da API do NVD"""
        cves = []

        for item in data.get('vulnerabilities', []):
            cve_data = item.get('cve', {})
            cve_id = cve_data.get('id', 'N/A')

            # Extrai descrição em inglês
            descriptions = cve_data.get('descriptions', [])
            description = 'Sem descrição disponível'
            for desc in descriptions:
                if desc.get('lang') == 'en':
                    description = desc.get('value', description)
                    break

            # Extrai métricas CVSS v3.1
            cvss_score = 0.0
            severity = 'N/A'
            metrics = cve_data.get('metrics', {})

            # Tenta CVSS 3.1 primeiro, depois 3.0
            cvss_data = metrics.get('cvssMetricV31', metrics.get('cvssMetricV30', []))
            if cvss_data:
                cvss_info = cvss_data[0].get('cvssData', {})
                cvss_score = cvss_info.get('baseScore', 0.0)
                severity = cvss_info.get('baseSeverity', 'N/A')

            # Filtra por threshold
            if cvss_score < CVE_SEVERITY_THRESHOLD:
                continue

            # Extrai vendor e produto
            vendor = 'N/A'
            product = 'N/A'
            configurations = cve_data.get('configurations', [])
            if configurations:
                for config in configurations:
                    for node in config.get('nodes', []):
                        for cpe_match in node.get('cpeMatch', []):
                            criteria = cpe_match.get('criteria', '')
                            parts = criteria.split(':')
                            if len(parts) >= 5:
                                vendor = parts[3] if parts[3] != '*' else vendor
                                product = parts[4] if parts[4] != '*' else product
                                break

            # Data de publicação
            published = cve_data.get('published', '')
            if published:
                try:
                    pub_dt = datetime.fromisoformat(published.replace('Z', '+00:00'))
                    published = pub_dt.strftime('%Y-%m-%d %H:%M')
                except ValueError:
                    published = published[:16]

            cves.append({
                'cve_id': cve_id,
                'description': description[:500],  # Limita tamanho
                'cvss_score': cvss_score,
                'severity': severity,
                'vendor': vendor.replace('_', ' ').title(),
                'product': product.replace('_', ' ').title(),
                'published': published
            })

        return cves

    async def send_cve_alert(self, channel, cve):
        """Envia embed formatado de alerta de CVE"""
        cve_id = cve['cve_id']
        cvss_score = cve['cvss_score']

        # Cor baseada na severidade
        if cvss_score >= 9.5:
            color = discord.Color.from_rgb(139, 0, 0)  # Dark red
        else:
            color = discord.Color.from_rgb(220, 20, 60)  # Crimson

        embed = discord.Embed(
            title=f"\U0001F6A8 CVE CRITICO DETECTADO",
            description=f"**{cve_id}**\n{'━' * 25}",
            color=color,
            timestamp=datetime.now(timezone.utc)
        )

        # Informações principais
        embed.add_field(
            name="\U0001F4CA CVSS Score",
            value=f"**{cvss_score}** ({cve['severity']})",
            inline=True
        )
        embed.add_field(
            name="\U0001F4E6 Produto",
            value=cve['product'],
            inline=True
        )
        embed.add_field(
            name="\U0001F3E2 Vendor",
            value=cve['vendor'],
            inline=True
        )
        embed.add_field(
            name="\U0001F4C5 Publicado",
            value=cve['published'],
            inline=True
        )

        # Descrição
        embed.add_field(
            name="\U0001F4DD Descricao",
            value=cve['description'][:400] + ('...' if len(cve['description']) > 400 else ''),
            inline=False
        )

        # Links
        nvd_link = f"https://nvd.nist.gov/vuln/detail/{cve_id}"
        mitre_link = f"https://cve.mitre.org/cgi-bin/cvename.cgi?name={cve_id}"

        embed.add_field(
            name="\U0001F517 Links",
            value=f"[NVD]({nvd_link}) | [MITRE]({mitre_link})",
            inline=False
        )

        embed.set_footer(text=f"CTI News Hub - Monitoramento de CVEs | Threshold: {CVE_SEVERITY_THRESHOLD}")

        try:
            await channel.send(embed=embed)
        except discord.HTTPException as e:
            logger.error(f"Erro ao enviar alerta de CVE: {e}")

    async def fetch_cve_details(self, cve_id):
        """Busca detalhes de um CVE específico na API"""
        session = await self.get_session()

        params = {'cveId': cve_id}
        headers = {'Accept': 'application/json'}
        if NVD_API_KEY:
            headers['apiKey'] = NVD_API_KEY

        try:
            async with session.get(NVD_API_URL, params=params, headers=headers) as resp:
                if resp.status != 200:
                    return None

                data = await resp.json()
                cves = self.parse_cve_response(data)
                return cves[0] if cves else None

        except aiohttp.ClientError as e:
            logger.error(f"Erro ao buscar CVE {cve_id}: {e}")
            return None

    @commands.command(name='cve', help='Busca detalhes de um CVE (ex: !cve CVE-2024-1234)')
    async def cve_lookup(self, ctx, cve_id: str):
        """Comando para buscar detalhes de um CVE específico"""
        # Normaliza o ID
        cve_id = cve_id.upper()
        if not cve_id.startswith('CVE-'):
            cve_id = f'CVE-{cve_id}'

        loading_msg = await ctx.send(f"Buscando detalhes de **{cve_id}**...")

        # Primeiro tenta no banco local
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
            # Busca na API do NVD
            cve_data = await self.fetch_cve_details(cve_id)

        try:
            await loading_msg.delete()
        except discord.HTTPException:
            pass

        if not cve_data:
            await ctx.send(f"CVE **{cve_id}** nao encontrado.")
            return

        # Envia embed com detalhes
        await self.send_cve_alert(ctx.channel, cve_data)

    @commands.command(name='cves', help='Lista ultimos CVEs criticos notificados')
    async def list_cves(self, ctx, limit: int = 5):
        """Lista últimos CVEs críticos notificados"""
        limit = min(limit, 10)  # Máximo 10
        cves = get_recent_cves(limit)

        if not cves:
            await ctx.send("Nenhum CVE critico registrado ainda.")
            return

        embed = discord.Embed(
            title="\U0001F6A8 Ultimos CVEs Criticos",
            description=f"Mostrando os **{len(cves)}** CVEs mais recentes (CVSS >= {CVE_SEVERITY_THRESHOLD})",
            color=discord.Color.from_rgb(220, 20, 60),
            timestamp=datetime.now(timezone.utc)
        )

        for cve in cves:
            cve_id, description, cvss_score, severity, vendor, product, published = cve
            nvd_link = f"https://nvd.nist.gov/vuln/detail/{cve_id}"

            embed.add_field(
                name=f"{cve_id} - CVSS {cvss_score}",
                value=f"**{product}** ({vendor})\n[Ver detalhes]({nvd_link})",
                inline=False
            )

        embed.set_footer(text=f"Use !cve <ID> para ver detalhes completos")

        await ctx.send(embed=embed)

    async def send_collected_cves(self, channel):
        """Envia os CVEs já coletados do banco de dados"""
        cves = get_recent_cves(10)

        if not cves:
            await channel.send("O banco de dados ainda não possui CVEs coletados.")
            return

        embed = discord.Embed(
            title="\U0001F6E1\uFE0F CTI News Hub - CVEs Coletados",
            description=f"Exibindo os **{len(cves)}** CVEs críticos mais recentes do banco de dados",
            color=discord.Color.from_rgb(0, 128, 255),
            timestamp=datetime.now(timezone.utc)
        )

        for cve in cves:
            cve_id, description, cvss_score, severity, vendor, product, published = cve
            nvd_link = f"https://nvd.nist.gov/vuln/detail/{cve_id}"

            embed.add_field(
                name=f"\U0001F534 {cve_id} - CVSS {cvss_score} ({severity})",
                value=f"**{product}** ({vendor})\n{description[:150]}{'...' if len(description or '') > 150 else ''}\n[Ver detalhes]({nvd_link})",
                inline=False
            )

        embed.set_footer(text=f"Use !cve <ID> para ver detalhes completos de um CVE")

        try:
            await channel.send(embed=embed)
        except discord.HTTPException as e:
            logger.error(f"Erro ao enviar embed de CVEs coletados: {e}")
            message = "**CVEs Críticos Coletados:**\n\n"
            for cve in cves[:5]:
                cve_id, description, cvss_score, severity, vendor, product, published = cve
                message += f"**{cve_id}** - CVSS {cvss_score} ({severity})\n{product} ({vendor})\n\n"
            await channel.send(message)

    @commands.command(name='checkcves', help='Forca verificacao manual de CVEs')
    async def manual_check(self, ctx):
        """Comando para verificar CVEs manualmente"""
        loading_msg = await ctx.send("Verificando CVEs críticos...")

        new_cves = await self._fetch_new_cves()

        try:
            await loading_msg.delete()
        except discord.HTTPException:
            pass

        if new_cves:
            logger.info(f"Enviando {len(new_cves)} novos CVEs críticos")
            for cve in new_cves:
                await self.send_cve_alert(ctx.channel, cve)
        else:
            total = len(get_recent_cves(100))
            embed = discord.Embed(
                title="\U0001F6E1\uFE0F CTI News Hub - Nenhum CVE Novo",
                description=(
                    "Nenhum CVE crítico novo foi encontrado no momento.\n"
                    f"Todas as fontes foram verificadas (CVSS >= {CVE_SEVERITY_THRESHOLD}).\n\n"
                    f"**{total}** CVEs já coletados no banco de dados.\n\n"
                    "Deseja ver os CVEs já coletados?"
                ),
                color=discord.Color.from_rgb(255, 165, 0),
                timestamp=datetime.now(timezone.utc)
            )
            embed.set_footer(text=f"Verificação automática a cada {CVE_CHECK_INTERVAL_HOURS}h")

            view = ShowAllCvesView(self)
            await ctx.send(embed=embed, view=view)


async def setup(bot):
    await bot.add_cog(CveCog(bot))
