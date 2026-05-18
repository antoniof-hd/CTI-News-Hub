import os
import logging
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# Configurações do Bot
TOKEN = os.getenv('DISCORD_TOKEN')
CHANNEL_ID = os.getenv('CHANNEL_ID')

# Validação de CHANNEL_ID
if CHANNEL_ID:
    try:
        CHANNEL_ID = int(CHANNEL_ID)
    except ValueError:
        CHANNEL_ID = None

# Configuração de Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('CTI News Hub')

# Fontes de notícias RSS
FEEDS = {
    # Brasileiras
    'Boletim Sec': 'https://boletimsec.com.br/feed/',
    'CaveiraTech': 'https://caveiratech.com/feed/',
    'Mente Binária': 'https://mentebinaria.com.br/feed/',
    'Seginfo': 'https://seginfo.com.br/feed/',

    # Internacionais - Notícias Gerais
    'The Hacker News': 'https://feeds.feedburner.com/TheHackersNews',
    'Bleeping Computer': 'https://www.bleepingcomputer.com/feed/',
    'Krebs on Security': 'https://krebsonsecurity.com/feed/',
    'Dark Reading': 'https://www.darkreading.com/rss_simple.asp',
    'SecurityWeek': 'https://www.securityweek.com/feed/',
    'SC Magazine': 'https://www.scmagazine.com/feed',
    'Infosecurity Magazine': 'https://www.infosecurity-magazine.com/rss/news/',
    'CSO Online': 'https://www.csoonline.com/feed/',
    'Security Affairs': 'https://securityaffairs.com/feed',
    'Graham Cluley': 'https://grahamcluley.com/feed/',
    'Naked Security (Sophos)': 'https://nakedsecurity.sophos.com/feed/',

    # Threat Intelligence & Research
    'DFIR Report': 'https://thedfirreport.com/feed/',
    'Threatpost': 'https://threatpost.com/feed/',
    'Unit 42 (Palo Alto)': 'https://unit42.paloaltonetworks.com/feed/',
    'Talos Intelligence': 'https://blog.talosintelligence.com/feeds/posts/default',
    'SentinelOne Labs': 'https://www.sentinelone.com/labs/feed/',
    'Mandiant': 'https://www.mandiant.com/resources/blog/rss.xml',
    'Microsoft Security': 'https://www.microsoft.com/en-us/security/blog/feed/',
    'Google TAG': 'https://blog.google/threat-analysis-group/rss/',

    # Governamentais / Alertas Oficiais
    'CISA Alerts': 'https://www.cisa.gov/cybersecurity-advisories/all.xml',
    'CERT-BR': 'https://www.cert.br/rss/certbr-rss.xml',
    'US-CERT': 'https://www.cisa.gov/uscert/ncas/alerts.xml',
}

# Emoji por categoria
CATEGORY_EMOJI = {
    'vulnerability': '\U0001F534',
    'ransomware': '\U0001F480',
    'breach': '\U0001F6A8',
    'malware': '\U0001F9A0',
    'apt': '\U0001F3AF',
    'zero-day': '\u26A0\uFE0F',
    'phishing': '\U0001F3A3',
    'patch': '\U0001F527',
    'default': '\U0001F4F0'
}

# Palavras-chave para categorização
KEYWORDS = {
    'vulnerability': ['cve', 'vulnerability', 'vulnerabilidade', 'falha', 'vuln'],
    'ransomware': ['ransomware', 'ransom'],
    'breach': ['breach', 'vazamento', 'leak', 'data breach', 'exposed'],
    'malware': ['malware', 'trojan', 'backdoor', 'rootkit'],
    'apt': ['apt', 'apt-', 'advanced persistent'],
    'zero-day': ['zero-day', '0-day', 'zero day'],
    'phishing': ['phishing', 'phish', 'scam'],
    'patch': ['patch', 'update', 'atualização', 'correção']
}

# Configurações de tempo
CHECK_INTERVAL_HOURS = 2
ARTICLE_AGE_LIMIT_HOURS = 6

# Configurações de CVE
CVE_CHECK_INTERVAL_HOURS = 1
CVE_SEVERITY_THRESHOLD = 9.0
NVD_API_URL = 'https://services.nvd.nist.gov/rest/json/cves/2.0'
NVD_API_KEY = os.getenv('NVD_API_KEY')  # Opcional, aumenta rate limit
