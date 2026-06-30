import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "pokenode.db")

def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    c = conn.cursor()

    # ── Original tables ──────────────────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id      TEXT PRIMARY KEY,
            coins        INTEGER DEFAULT 0,
            trainer_level INTEGER DEFAULT 1,
            xp           INTEGER DEFAULT 0,
            starter      TEXT    DEFAULT NULL,
            shiny_count  INTEGER DEFAULT 0,
            last_checkin TEXT    DEFAULT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS shinies (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    TEXT,
            username   TEXT,
            pokemon    TEXT,
            claimed_at TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT,
            event_type  TEXT,
            description TEXT,
            created_by  TEXT,
            ends_at     TEXT,
            active      INTEGER DEFAULT 1
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS event_participants (
            event_id INTEGER,
            user_id  TEXT,
            username TEXT,
            PRIMARY KEY (event_id, user_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            offerer_id   TEXT,
            offerer_name TEXT,
            target_id    TEXT,
            offer        TEXT,
            want         TEXT,
            status       TEXT DEFAULT 'pending',
            created_at   TEXT
        )
    """)

    # ── New: server league standings ─────────────────────────────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS league_standings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     TEXT UNIQUE,
            username    TEXT,
            wins        INTEGER DEFAULT 0,
            losses      INTEGER DEFAULT 0,
            draws       INTEGER DEFAULT 0,
            points      INTEGER DEFAULT 0,
            rank_title  TEXT    DEFAULT 'Unranked',
            season      INTEGER DEFAULT 1,
            updated_at  TEXT    DEFAULT (datetime('now'))
        )
    """)

    # ── New: Cobblemon competitive meta (VGC-style tier list) ────────────────
    c.execute("""
        CREATE TABLE IF NOT EXISTS cobblemon_meta (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            pokemon     TEXT    UNIQUE,
            tier        TEXT,
            role        TEXT,
            usage_pct   REAL    DEFAULT 0.0,
            viability   INTEGER DEFAULT 5,
            notes       TEXT,
            updated_at  TEXT    DEFAULT (datetime('now'))
        )
    """)

    conn.commit()
    conn.close()
    print("✅ Database initialized.")

# ── Helper functions used by cogs ────────────────────────────────────────────

def get_user(user_id: str) -> dict | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None

def ensure_user(user_id: str, username: str = ""):
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,)
    )
    conn.commit()
    conn.close()

def add_coins(user_id: str, amount: int):
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,)
    )
    conn.execute(
        "UPDATE users SET coins = coins + ? WHERE user_id = ?", (amount, user_id)
    )
    conn.commit()
    conn.close()

def get_coins(user_id: str) -> int:
    conn = get_conn()
    row = conn.execute("SELECT coins FROM users WHERE user_id=?", (user_id,)).fetchone()
    conn.close()
    return row["coins"] if row else 0

def get_league_standings(season: int = 1, limit: int = 25) -> list[dict]:
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM league_standings WHERE season=?
           ORDER BY points DESC, wins DESC LIMIT ?""",
        (season, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def record_match(winner_id: str, winner_name: str,
                 loser_id: str, loser_name: str, season: int = 1):
    conn = get_conn()
    for uid, uname in [(winner_id, winner_name), (loser_id, loser_name)]:
        conn.execute(
            """INSERT OR IGNORE INTO league_standings (user_id, username, season)
               VALUES (?, ?, ?)""", (uid, uname, season)
        )
    conn.execute(
        """UPDATE league_standings
           SET wins=wins+1, points=points+3, updated_at=datetime('now')
           WHERE user_id=? AND season=?""", (winner_id, season)
    )
    conn.execute(
        """UPDATE league_standings
           SET losses=losses+1, updated_at=datetime('now')
           WHERE user_id=? AND season=?""", (loser_id, season)
    )
    conn.commit()
    conn.close()

def get_meta_list(tier: str | None = None) -> list[dict]:
    conn = get_conn()
    if tier:
        rows = conn.execute(
            "SELECT * FROM cobblemon_meta WHERE tier=? ORDER BY usage_pct DESC",
            (tier,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM cobblemon_meta ORDER BY viability DESC, usage_pct DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def upsert_meta(pokemon: str, tier: str, role: str,
                usage_pct: float, viability: int, notes: str = ""):
    conn = get_conn()
    conn.execute(
        """INSERT INTO cobblemon_meta (pokemon, tier, role, usage_pct, viability, notes)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT(pokemon) DO UPDATE SET
               tier=excluded.tier, role=excluded.role,
               usage_pct=excluded.usage_pct, viability=excluded.viability,
               notes=excluded.notes, updated_at=datetime('now')""",
        (pokemon, tier, role, usage_pct, viability, notes)
    )
    conn.commit()
    conn.close()

def seed_meta():
    """Seed some initial Cobblemon VGC meta data if table is empty."""
    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) FROM cobblemon_meta").fetchone()[0]
    conn.close()
    if count > 0:
        return
    meta_seed = [
        ("Mewtwo",      "Uber",  "Sweeper",    18.4, 10, "Dominant special attacker, ban-worthy in most formats"),
        ("Garchomp",    "OU",    "Wallbreaker", 14.2, 9,  "Sand Veil + high speed/attack, top physical threat"),
        ("Dragonite",   "OU",    "Sweeper",    12.7, 9,  "Multiscale + Extreme Speed makes it very bulky and fast"),
        ("Tyranitar",   "OU",    "Tank",       11.9, 8,  "Sets Sandstorm, huge SpDef, great role compression"),
        ("Ferrothorn",  "OU",    "Support",    10.5, 8,  "Spikes + Leech Seed + Iron Barbs, stops most water types"),
        ("Blissey",     "OU",    "Wall",        9.3, 7,  "Astronomical HP, best special wall in the game"),
        ("Mimikyu",     "OU",    "Disruptor",   8.8, 8,  "Disguise lets it set up reliably, Fairy/Ghost typing"),
        ("Rotom-Wash",  "OU",    "Pivot",       8.1, 8,  "Immune to Ground, resists Flying+Steel, Volt Switch"),
        ("Clefable",    "OU",    "Support",     7.6, 7,  "Magic Guard + Unaware, great utility mon"),
        ("Breloom",     "UU",    "Sweeper",     6.9, 7,  "Technician + Spore, fastest sleep move user"),
        ("Salamence",   "UU",    "Sweeper",     6.4, 7,  "Intimidate + Moxie options, strong mixed attacker"),
        ("Gengar",      "UU",    "Sweeper",     5.8, 6,  "Levitate + strong Ghost STAB, good speed tier"),
        ("Scizor",      "UU",    "Pivot",       5.3, 7,  "Bullet Punch priority + U-turn, great typing"),
        ("Togekiss",    "UU",    "Support",     4.9, 6,  "Serene Grace Air Slash flinch, Follow Me support"),
        ("Machamp",     "RU",    "Tank",        3.7, 5,  "No Guard + Dynamic Punch, great coverage"),
        ("Arcanine",    "RU",    "Pivot",       3.2, 5,  "Intimidate + Extreme Speed, flexible roles"),
        ("Lapras",      "RU",    "Wall",        2.8, 4,  "Good bulk + Water Absorb, Perish Song support"),
        ("Wobbuffet",   "RU",    "Trapper",     2.1, 4,  "Shadow Tag, Counter/Mirror Coat, Encore"),
        ("Stantler",    "NU",    "Support",     1.5, 3,  "Psych Up + Baton Pass, niche but functional"),
        ("Beautifly",   "NU",    "Sweeper",     0.8, 2,  "Swarm + Bug Buzz, very frail but hard-hitting"),
    ]
    for row in meta_seed:
        upsert_meta(*row)
    print("✅ Meta seeded.")

init_db()
seed_meta()
