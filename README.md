# CTI News Hub

Bot Discord para monitoramento de Cyber Threat Intelligence (CTI). Agrega noticias de seguranca cibernetica de multiplas fontes e monitora CVEs criticos em tempo real.

## Funcionalidades

- **Agregador de Noticias**: Monitora 25+ fontes de noticias de cybersecurity (brasileiras e internacionais)
- **Alertas de CVE**: Monitoramento automatico de CVEs criticos (CVSS >= 9.0) via API do NVD
- **Categorizacao Automatica**: Classifica noticias por tipo (ransomware, vulnerabilidade, malware, etc.)
- **Banco de Dados Local**: Armazena historico de noticias e CVEs notificados
- **Embeds Formatados**: Alertas visuais com informacoes detalhadas

## Requisitos

- Python 3.10+
- Conta Discord com permissao para criar bots
- Token de bot Discord

## Instalacao

1. Clone o repositorio:
```bash
git clone https://github.com/seu-usuario/CTI-News-Hub.git
cd CTI-News-Hub
```

2. Instale as dependencias:
```bash
pip install -r requirements.txt
```

3. Configure as variaveis de ambiente. Crie um arquivo `.env`:
```env
DISCORD_TOKEN=seu_token_do_discord
CHANNEL_ID=id_do_canal_para_alertas
NVD_API_KEY=sua_api_key_opcional
```

4. Execute o bot:
```bash
python bot.py
```

## Configuracao

### Variaveis de Ambiente

| Variavel | Descricao | Obrigatorio |
|----------|-----------|-------------|
| `DISCORD_TOKEN` | Token do bot Discord | Sim |
| `CHANNEL_ID` | ID do canal para enviar alertas | Sim |
| `NVD_API_KEY` | API key do NVD (aumenta rate limit) | Nao |

### Configuracoes em `config.py`

| Configuracao | Padrao | Descricao |
|--------------|--------|-----------|
| `CHECK_INTERVAL_HOURS` | 2 | Intervalo de verificacao de noticias (horas) |
| `ARTICLE_AGE_LIMIT_HOURS` | 6 | Idade maxima de artigos para notificar (horas) |
| `CVE_CHECK_INTERVAL_HOURS` | 1 | Intervalo de verificacao de CVEs (horas) |
| `CVE_SEVERITY_THRESHOLD` | 9.0 | Score minimo CVSS para alertar |

## Comandos

### Noticias

| Comando | Descricao |
|---------|-----------|
| `!news` | Forca verificacao manual de noticias em todas as fontes |
| `!search <termo>` | Busca artigos salvos no banco de dados |

### CVEs

| Comando | Descricao |
|---------|-----------|
| `!cve <CVE-ID>` | Busca detalhes de um CVE especifico |
| `!cves [limite]` | Lista ultimos CVEs criticos notificados (padrao: 5, max: 10) |
| `!checkcves` | Forca verificacao manual de CVEs criticos |

### Estatisticas

| Comando | Descricao |
|---------|-----------|
| `!stats` | Mostra estatisticas do bot (artigos, fontes, intervalo) |
| `!sources` | Lista todas as fontes de noticias monitoradas |
| `!ping` | Verifica latencia do bot |

### Menu Interativo

| Comando | Descricao |
|---------|-----------|
| `!menu` | Abre o painel interativo com todas as opcoes |
| `!clear [n]` | Remove mensagens do bot no canal (max: 500) |

### Ajuda

| Comando | Descricao |
|---------|-----------|
| `!help` | Lista todos os comandos disponiveis |
| `!help <comando>` | Mostra ajuda detalhada de um comando |

## Fontes Monitoradas

### Brasileiras
- Boletim Sec
- CaveiraTech
- Mente Binaria
- Seginfo
- CERT-BR

### Internacionais - Noticias
- The Hacker News
- Bleeping Computer
- Krebs on Security
- Dark Reading
- SecurityWeek
- SC Magazine
- Infosecurity Magazine
- CSO Online
- Security Affairs
- Graham Cluley
- Naked Security (Sophos)

### Threat Intelligence & Research
- DFIR Report
- Threatpost
- Unit 42 (Palo Alto)
- Talos Intelligence
- SentinelOne Labs
- Mandiant
- Microsoft Security
- Google TAG

### Governamentais / Alertas Oficiais
- CISA Alerts
- US-CERT

## Estrutura do Projeto

```
CTI-News-Hub/
├── bot.py              # Ponto de entrada principal
├── config.py           # Configuracoes e constantes
├── requirements.txt    # Dependencias Python
├── .env.example        # Template de variaveis de ambiente
├── LICENSE             # Licenca MIT
├── cogs/
│   ├── __init__.py
│   ├── news.py         # Cog de noticias RSS
│   ├── cve.py          # Cog de monitoramento CVE
│   ├── stats.py        # Cog de estatisticas e ajuda
│   └── menu.py         # Cog de menu interativo
├── database/
│   ├── __init__.py
│   └── db.py           # Funcoes de banco de dados SQLite
└── utils/
    ├── __init__.py
    └── categorizer.py  # Categorizacao automatica de artigos
```

## API do NVD

O bot utiliza a API publica do National Vulnerability Database (NVD) para monitorar CVEs criticos.

- **Endpoint**: `https://services.nvd.nist.gov/rest/json/cves/2.0`
- **Rate Limit (sem API key)**: 5 requests / 30 segundos
- **Rate Limit (com API key)**: 50 requests / 30 segundos

Para obter uma API key gratuita: https://nvd.nist.gov/developers/request-an-api-key

## Exemplo de Alertas

### Alerta de CVE Critico
```
+------------------------------------------+
|  ALERTA CVE CRITICO DETECTADO            |
|  CVE-2024-XXXXX                          |
|------------------------------------------|
|  CVSS: 9.8 (CRITICAL)                    |
|  Produto: Apache Log4j                   |
|  Vendor: Apache                          |
|  Publicado: 2024-01-15 14:30             |
|------------------------------------------|
|  Descricao:                              |
|  Remote code execution vulnerability...  |
|------------------------------------------|
|  Links: NVD | MITRE                      |
+------------------------------------------+
```

## Logs

O bot gera logs em dois locais:
- **Console**: Saida padrao
- **Arquivo**: `bot.log`

## Licenca

MIT License

## Contribuicao

Contribuicoes sao bem-vindas! Abra uma issue ou pull request.
