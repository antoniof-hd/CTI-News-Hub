import sqlite3
from config import logger

DATABASE_PATH = 'news_bot.db'


def get_connection():
    """Retorna conexão com o banco de dados"""
    return sqlite3.connect(DATABASE_PATH)


def init_db():
    """Inicializa o banco de dados SQLite"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                title TEXT NOT NULL,
                link TEXT UNIQUE NOT NULL,
                published TIMESTAMP,
                category TEXT,
                notified INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        c.execute('''
            CREATE TABLE IF NOT EXISTS cves (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cve_id TEXT UNIQUE NOT NULL,
                description TEXT,
                cvss_score REAL,
                severity TEXT,
                vendor TEXT,
                product TEXT,
                published TIMESTAMP,
                notified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
    logger.info("Banco de dados inicializado")


def save_article(source, title, link, published, category):
    """Salva artigo no banco de dados"""
    try:
        with get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                INSERT INTO articles (source, title, link, published, category, notified)
                VALUES (?, ?, ?, ?, ?, 1)
            ''', (source, title, link, published, category))
            conn.commit()
        logger.info(f"Artigo salvo: {title[:50]}...")
        return True
    except sqlite3.IntegrityError:
        return False  # Artigo já existe


def get_article_count():
    """Retorna total de artigos no banco"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('SELECT COUNT(*) FROM articles')
        count = c.fetchone()[0]
    return count


def search_articles(query, limit=10):
    """Busca artigos por termo no título"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('''
            SELECT source, title, link, published
            FROM articles
            WHERE title LIKE ?
            ORDER BY published DESC
            LIMIT ?
        ''', (f'%{query}%', limit))
        return c.fetchall()


def save_cve(cve_id, description, cvss_score, severity, vendor, product, published):
    """Salva CVE no banco de dados"""
    try:
        with get_connection() as conn:
            c = conn.cursor()
            c.execute('''
                INSERT INTO cves (cve_id, description, cvss_score, severity, vendor, product, published)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (cve_id, description, cvss_score, severity, vendor, product, published))
            conn.commit()
        logger.info(f"CVE salvo: {cve_id}")
        return True
    except sqlite3.IntegrityError:
        return False  # CVE já existe


def cve_exists(cve_id):
    """Verifica se CVE já foi notificado"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('SELECT 1 FROM cves WHERE cve_id = ?', (cve_id,))
        return c.fetchone() is not None


def get_recent_cves(limit=10):
    """Retorna CVEs recentes"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('''
            SELECT cve_id, description, cvss_score, severity, vendor, product, published
            FROM cves
            ORDER BY notified_at DESC
            LIMIT ?
        ''', (limit,))
        return c.fetchall()


def get_cve_by_id(cve_id):
    """Busca CVE específico por ID"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('''
            SELECT cve_id, description, cvss_score, severity, vendor, product, published
            FROM cves
            WHERE cve_id = ?
        ''', (cve_id,))
        return c.fetchone()


def get_recent_articles(limit=15):
    """Retorna artigos mais recentes do banco"""
    with get_connection() as conn:
        c = conn.cursor()
        c.execute('''
            SELECT source, title, link, published, category
            FROM articles
            ORDER BY published DESC
            LIMIT ?
        ''', (limit,))
        return c.fetchall()
