import sqlite3

DB_PATH = "leads.db"
MAX_LEN = 50

# Raw website hosts we know about -> clean source name
HOST_MAP = {
    "perplexity.ai": "perplexity",
    "www.perplexity.ai": "perplexity",
    "chatgpt.com": "chatgpt",
    "chat.openai.com": "chatgpt",
    "gemini.google.com": "gemini",
    "claude.ai": "claude",
    "copilot.microsoft.com": "copilot",
    "www.google.com": "google",
    "google.com": "google",
    "www.linkedin.com": "linkedin",
    "linkedin.com": "linkedin",
    "www.instagram.com": "instagram",
    "l.instagram.com": "instagram",
}

# Things people type in the "how did you hear about us" box -> clean source name
TEXT_ALIASES = {
    "chat gpt": "chatgpt",
    "gpt": "chatgpt",
    "openai": "chatgpt",
    "perplexity ai": "perplexity",
    "ig": "instagram",
    "insta": "instagram",
    "li": "linkedin",
    "google search": "google",
}


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = connect()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS sources (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS leads (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            name               TEXT NOT NULL,
            email              TEXT NOT NULL,
            detected_source_id INTEGER REFERENCES sources(id),
            stated_source_id   INTEGER REFERENCES sources(id),
            source_id          INTEGER REFERENCES sources(id),
            last_source_id     INTEGER REFERENCES sources(id),
            created_at         TEXT DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    # older databases made before last touch existed
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(leads)")]
    if "last_source_id" not in cols:
        conn.execute("ALTER TABLE leads ADD COLUMN last_source_id INTEGER REFERENCES sources(id)")
    conn.commit()
    conn.close()


def clean_detected(raw):
    """Turn a referrer host or utm_source value into a clean source name."""
    raw = (raw or "").strip().lower()[:MAX_LEN]
    if not raw or raw == "direct":
        return "direct"
    if raw in HOST_MAP:
        return HOST_MAP[raw]
    if raw.startswith("www.") and raw[4:] in HOST_MAP:
        return HOST_MAP[raw[4:]]
    return HOST_MAP.get(raw.removeprefix("www."), raw)


def clean_stated(raw):
    """Turn whatever the person typed into a clean source name (or None)."""
    raw = " ".join((raw or "").split()).lower()[:MAX_LEN]
    if not raw:
        return None
    return TEXT_ALIASES.get(raw, raw)


def get_or_create_source(conn, name):
    """The python .get() idea: reuse the row if it exists, else make it."""
    if name is None:
        return None
    row = conn.execute("SELECT id FROM sources WHERE name = ?", (name,)).fetchone()
    if row:
        return row["id"]
    cur = conn.execute("INSERT INTO sources (name) VALUES (?)", (name,))
    return cur.lastrowid


def save_lead(name, email, detected_raw, stated_raw, last_raw=None):
    detected = clean_detected(detected_raw)
    stated = clean_stated(stated_raw)
    # What the person says wins. Otherwise use what we detected.
    final = stated if stated else detected
    # last touch: if the page did not send one, it is the same as the first
    last = clean_detected(last_raw) if last_raw else detected

    conn = connect()
    detected_id = get_or_create_source(conn, detected)
    stated_id = get_or_create_source(conn, stated)
    final_id = get_or_create_source(conn, final)
    last_id = get_or_create_source(conn, last)
    conn.execute(
        "INSERT INTO leads (name, email, detected_source_id, stated_source_id, source_id, last_source_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (name, email, detected_id, stated_id, final_id, last_id),
    )
    conn.commit()
    conn.close()
    return final


def leads_per_source():
    conn = connect()
    rows = conn.execute(
        "SELECT s.name AS source, COUNT(*) AS leads "
        "FROM leads l JOIN sources s ON s.id = l.source_id "
        "GROUP BY s.name ORDER BY leads DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def recent_leads(limit=10):
    conn = connect()
    rows = conn.execute(
        "SELECT l.name, l.email, d.name AS detected, st.name AS stated, f.name AS final, "
        "la.name AS last, l.created_at "
        "FROM leads l "
        "LEFT JOIN sources d  ON d.id  = l.detected_source_id "
        "LEFT JOIN sources st ON st.id = l.stated_source_id "
        "LEFT JOIN sources f  ON f.id  = l.source_id "
        "LEFT JOIN sources la ON la.id = l.last_source_id "
        "ORDER BY l.id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def quality_stats():
    """Numbers that tell us if the tracking itself is healthy."""
    conn = connect()
    total = conn.execute("SELECT COUNT(*) FROM leads").fetchone()[0]
    direct = conn.execute(
        "SELECT COUNT(*) FROM leads l JOIN sources s ON s.id = l.source_id WHERE s.name = 'direct'"
    ).fetchone()[0]
    # Comparable = the person told us a source, so we can check our detection
    comparable = conn.execute(
        "SELECT COUNT(*) FROM leads WHERE stated_source_id IS NOT NULL"
    ).fetchone()[0]
    matched = conn.execute(
        "SELECT COUNT(*) FROM leads WHERE stated_source_id IS NOT NULL "
        "AND stated_source_id = detected_source_id"
    ).fetchone()[0]
    conn.close()

    def pct(a, b):
        return round(100 * a / b, 1) if b else None

    return {
        "total_leads": total,
        "capture_rate": pct(total - direct, total),
        "direct_rate": pct(direct, total),
        "comparable_leads": comparable,
        "detection_accuracy": pct(matched, comparable),
    }
