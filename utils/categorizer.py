from config import KEYWORDS, CATEGORY_EMOJI


def categorize_article(title):
    """Categoriza artigo baseado em palavras-chave no título"""
    title_lower = title.lower()

    for category, keywords in KEYWORDS.items():
        if any(keyword in title_lower for keyword in keywords):
            return category

    return 'default'


def get_emoji_for_article(title):
    """Retorna emoji apropriado baseado na categoria"""
    category = categorize_article(title)
    return CATEGORY_EMOJI.get(category, CATEGORY_EMOJI['default'])
