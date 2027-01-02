import asyncio
import functools
import inspect
import logging
import os
import sqlite3
import time
import weakref
import zlib
from collections import deque
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar

import aiosqlite

from .data import BIKES, BOSS_FULL, DON_STREET, FAMOUS, GIRL_MAX, STREETS, TIER_SHARE, UNITS

log = logging.getLogger(__name__)


def tier_of(ward, name) -> int:
    """Ko'cha toifasi nomidan aniqlanadi — har safar bir xil."""
    if (ward, name) in FAMOUS:
        return 1
    k = zlib.crc32(f"{ward}/{name}".encode()) % 100
    return 2 if k < TIER_SHARE[0] else 3 if k < TIER_SHARE[1] else 4


conn: aiosqlite.Connection | None = None
PATH = ":memory:"

# ------------------------------------------------------------------ kuzatuv: har bir pul/oziq/odam o'zgarishi shu yerga yoziladi (watch.py o'qiydi)
SRC: ContextVar[str] = ContextVar("src", default="?")     # hozir qaysi bo'lim ishlayapti
WHO: ContextVar[int] = ContextVar("who", default=0)       # hozir kimning bosishi bajarilyapti
EVENTS: deque = deque(maxlen=100000)


class _Args(tuple):
    """So'rov qiymatlari + qaysi bo'lim yuborgani."""
    src = "?"


class _Rows(list):
    src = "?"


class _Conn(sqlite3.Connection):
    src = "?"

    def execute(self, sql, args=(), /):
        self.src = getattr(args, "src", "?")
        return super().execute(sql, args)

    def executemany(self, sql, rows, /):
        self.src = getattr(rows, "src", "?")
        return super().executemany(sql, rows)


def _tag(args, cls=_Args):
    out = cls(args)
    out.src = SRC.get()
    return out


@contextmanager
def source(name):
    """Shu blok ichidagi pul harakatlari «name» bo'limiga yoziladi."""
    token = SRC.set(name)
    try:
        yield
    finally:
        SRC.reset(token)


def tagged(name):
    def deco(fn):
        @functools.wraps(fn)
        async def run_(*a, **k):
            with source(name):
                return await fn(*a, **k)
        return run_
    return deco


def note(kind, **data):
    (_fresh if _owner else EVENTS).append((kind, time.time(), data))


# ------------------------------------------------------------------ yaxlit amallar: yo hammasi saqlanadi, yo hech biri
WAIT_SEC = 20               # navbat egasi shuncha vaqt hech narsa qilmay tursa, bitta osilib qolgan ish butun o'yinni to'xtatib turmasin
_turn = asyncio.Lock()      # bazaga bir vaqtda bitta amal yozadi
_owner = None               # o'sha amalni bajarayotgan vazifa (asyncio.Task)
_moves = 0                  # egasining bazaga murojaatlari: boshlanganda +1, tugaganda +1 (toq son — hozir baza ishlayapti)
_waiting = 0                # navbat kutayotganlar soni
_guard = None               # navbatni kuzatayotgan vazifa
_dropped = weakref.WeakSet()        # osilib qolgani uchun ishi bekor qilingan vazifalar
LATE = "bu ish osilib qolgani uchun bekor qilingan"
_after: list = []           # amal saqlangandan keyin qilinadigan ishlar: xabarlar shundagina yo'lga chiqadi
_fresh: list = []           # hali saqlanmagan pul harakatlari (saqlangach EVENTS ga o'tadi)


@contextmanager
def _busy():
    """Navbat egasi baza bilan ishlayapti: disk sekin bo'lsa ham uni hech kim chetlatmaydi."""
    global _moves
    mine = _owner is asyncio.current_task()
    _moves += mine
    try:
        yield
    finally:
        _moves += mine


async def _watch():
    """Navbat egasi WAIT_SEC davomida hech narsa qilmay osilib tursa (koddagi xato), ishi bekor bo'ladi va navbat keyingisiga o'tadi.
    Sekin, lekin ishlayotganiga va uzun navbatga tegilmaydi."""
    global _owner
    seen, idle = None, 0
    while _waiting:
        await asyncio.sleep(WAIT_SEC / 4)
        idle = idle + 1 if _owner and _moves % 2 == 0 and seen == (_owner, _moves) else 0
        seen = _owner, _moves
        if idle >= 4:
            log.error("baza navbati %s soniyadan beri band, osilib qolgan ish bekor qilindi: %s", WAIT_SEC, _owner)
            _dropped.add(_owner)
            _owner, seen = None, None
            _after.clear()
            _fresh.clear()
            try:
                await conn.rollback()
            finally:
                _turn.release()


async def _enter(me):
    global _owner, _guard, _waiting
    _waiting += 1
    try:
        if _turn.locked() and (_guard is None or _guard.done()):
            _guard = asyncio.create_task(_watch())
        await _turn.acquire()
    finally:
        _waiting -= 1
    _owner = me


async def _leave(me, ok=True):
    global _owner
    if me in _dropped and ok:
        raise RuntimeError(LATE)
    if _owner is not me:        # Telegramga so'rov ketganda allaqachon saqlangan
        return
    jobs = _after[:]
    _after.clear()
    try:
        with _busy():
            if not ok:
                await conn.rollback()
            elif conn.in_transaction:
                try:
                    await conn.commit()
                except Exception:       # masalan, serverda joy tugagan
                    await conn.rollback()
                    ok = False
                    raise
    finally:
        if ok:
            EVENTS.extend(_fresh)
        _fresh.clear()
        _owner = None
        _turn.release()
    for fn, args in jobs if ok else ():
        try:
            res = fn(*args)
            if inspect.isawaitable(res):
                await res
        except Exception:           # bittasi chiqmasa, qolganlari (boshqalarga xabarlar) qolib ketmasin
            log.exception("amaldan keyingi ish: %s", getattr(fn, "__qualname__", fn))


@asynccontextmanager
async def hold():
    """Blok ichidagi hamma yozuv birga saqlanadi. O'rtada xato chiqsa yoki bot o'chib qolsa, birortasi ham bo'lmagandek qoladi:
    pul yechilib tovar berilmay, odam jo'natilib yo'lda qolib ketmaydi. Shu vaqtda bazaga boshqa hech kim yozmaydi.
    Ichida Telegramga so'rov ketsa (release), shu yergacha bo'lgani saqlanadi: tarmoqni kutib, boshqalarni ushlab turmaydi."""
    me = asyncio.current_task()
    if _owner is me:            # ichma-ich: tashqaridagisi bilan birga saqlanadi
        yield
        return
    if me in _dropped:          # boshi bekor qilingan ishning davomi ham bajarilmaydi
        raise RuntimeError(LATE)
    await _enter(me)
    try:
        yield
    except BaseException:
        await _leave(me, False)
        raise
    else:
        await _leave(me)
    finally:
        _dropped.discard(me)


def whole(fn):
    """Funksiya boshidan oxirigacha bitta yaxlit amal."""
    @functools.wraps(fn)
    async def run_(*a, **k):
        async with hold():
            return await fn(*a, **k)
    return run_


async def release():
    """Shu vazifa boshlagan amalni shu yerda saqlab, navbatni bo'shatadi."""
    await _leave(asyncio.current_task())


async def after(fn, *args):
    """fn(*args) amal saqlangandan keyin bajariladi; amal bekor bo'lsa, bajarilmaydi. Amaldan tashqarida — darhol."""
    me = asyncio.current_task()
    if _owner is me:
        _after.append((fn, args))
        return
    if me in _dropped:
        raise RuntimeError(LATE)
    res = fn(*args)
    if inspect.isawaitable(res):
        await res


@asynccontextmanager
async def part():
    """Katta amal ichidagi mustaqil bo'lak: unda xato chiqsa, faqat o'zi bekor bo'ladi. Tashqarida ishlatilsa — oddiy hold()."""
    me = asyncio.current_task()
    if _owner is not me:
        async with hold():
            yield
        return
    jobs, events = len(_after), len(_fresh)
    if not conn.in_transaction:
        await conn.execute("BEGIN")
    await conn.execute("SAVEPOINT part")
    try:
        yield
    except BaseException:
        if _owner is me:        # Telegramga so'rov ketgan bo'lsa, shu yergacha bo'lgani allaqachon saqlangan
            await conn.execute("ROLLBACK TO part")
            await conn.execute("RELEASE part")
            del _after[jobs:], _fresh[events:]
        raise
    if _owner is me:
        await conn.execute("RELEASE part")


TRIES = 3                   # shuncha marta ketma-ket chiqmagan ish zaxira yo'li bilan yakunlanadi
_bad: dict = {}             # (ish, qator raqami) -> ketma-ket necha marta xato chiqqani


async def each(name, rows, job, spare=None, key="id"):
    """Fon vazifasi: har bir qator alohida yaxlit amal. Bittasida xato chiqsa, faqat o'sha bekor bo'ladi (go'yo boshlanmagan) va keyingi
    safar qayta uriniladi, qolganlari davom etadi. TRIES marta ketma-ket chiqmasa, spare(qator) uni xavfsiz yakunlaydi: hech kim osilib qolmaydi."""
    for r in rows:
        k = (name, r[key])
        try:
            async with part():
                await job(r)
            _bad.pop(k, None)
        except Exception:
            log.exception("%s %s", *k)
            _bad[k] = _bad.get(k, 0) + 1
            if spare and _bad[k] >= TRIES:
                try:
                    async with part():
                        await spare(r)
                    _bad.pop(k, None)
                except Exception:
                    log.exception("%s %s: zaxira yo'li ham chiqmadi", *k)


BOSS: set = set()         # ♾ cheksiz rejimdagi bosh admin hisoblari (boss.py): kunlik cheklovsiz, reytingsiz


async def _install_watch():
    """Vaqtinchalik (TEMP) triggerlar: faqat shu ulanishda yashaydi, baza faylining tuzilishiga tegmaydi."""
    raw = conn._conn

    def ev(uid, dy, df, dx, goods):
        df = round(df, 6)       # oziq kasr son: (x+100)-x ba'zan 100.00000000000011 chiqadi — bu ortiqcha emas
        _fresh.append(("m", time.time(), uid, dy, df, dx, goods, raw.src))

    def own(new, ward, name):
        _fresh.append(("t", time.time(), new, f"{ward}, {name}", raw.src))

    await conn.create_function("w_ev", 5, ev)
    await conn.create_function("w_cost", 1, lambda k: (UNITS.get(k) or BIKES.get(k) or {"price": 0})["price"])        # narxni admin o'zgartirishi mumkin (tune.py)
    await conn.create_function("w_own", 3, own)
    d = lambda *cols: "+".join(f"NEW.{c}-OLD.{c}" for c in cols)
    more = " OR ".join(f"NEW.bikes_{k}>OLD.bikes_{k}" for k in BIKES)
    bikes = f"CASE WHEN {more} THEN " + "+".join(f"MAX(0, NEW.bikes_{k}-OLD.bikes_{k})*w_cost('{k}')" for k in BIKES) + " ELSE 0 END"
    # safe va ombor ham qo'shib hisoblanadi: o'z pulini safega solish — daromad emas
    await conn.executescript(f"""
        CREATE TEMP TRIGGER w_player AFTER UPDATE ON main.players
        WHEN NEW.boss=0 AND OLD.boss=0 AND ({d('yuan', 'safe')}!=0 OR {d('food', 'stock')}!=0 OR NEW.xp!=OLD.xp OR {more})
        BEGIN SELECT w_ev(NEW.user_id, {d('yuan', 'safe')}, {d('food', 'stock')}, NEW.xp-OLD.xp, {bikes}); END;
        CREATE TEMP TRIGGER w_boss AFTER UPDATE ON main.players WHEN NEW.boss=1 AND (NEW.yuan!={BOSS_FULL} OR NEW.food!={BOSS_FULL})
        BEGIN UPDATE players SET yuan={BOSS_FULL}, food={BOSS_FULL} WHERE user_id=NEW.user_id; END;
        CREATE TEMP TRIGGER w_member AFTER INSERT ON main.members WHEN NOT EXISTS (SELECT 1 FROM main.players WHERE user_id=NEW.owner_id AND boss=1)
        BEGIN SELECT w_ev(NEW.owner_id, 0, 0, 0, w_cost(NEW.type)); END;
        CREATE TEMP TRIGGER w_seq AFTER DELETE ON main.members
        BEGIN UPDATE member_seq SET last=OLD.id WHERE last<OLD.id; END;
        CREATE TEMP TRIGGER w_street AFTER UPDATE OF owner_id ON main.territories
        WHEN NEW.owner_id IS NOT NULL AND NEW.owner_id IS NOT OLD.owner_id
        BEGIN SELECT w_own(NEW.owner_id, NEW.ward, NEW.name); END;""")

SCHEMA = """
CREATE TABLE IF NOT EXISTS players(
    user_id INTEGER PRIMARY KEY,
    username TEXT,
    name TEXT NOT NULL,
    gang TEXT NOT NULL UNIQUE COLLATE NOCASE,
    yuan INTEGER NOT NULL DEFAULT 0,
    role TEXT NOT NULL DEFAULT 'sardor',
    commander_id INTEGER,
    bikes_eski INTEGER NOT NULL DEFAULT 0,
    bikes_kocha INTEGER NOT NULL DEFAULT 0,
    bikes_kuchli INTEGER NOT NULL DEFAULT 0,
    last_work INTEGER NOT NULL DEFAULT 0,
    betrayals INTEGER NOT NULL DEFAULT 0,
    tax_earned INTEGER NOT NULL DEFAULT 0,
    banned INTEGER NOT NULL DEFAULT 0,
    created INTEGER
);
CREATE TABLE IF NOT EXISTS territories(
    id INTEGER PRIMARY KEY,
    ward TEXT NOT NULL,
    name TEXT NOT NULL,
    owner_id INTEGER,
    level INTEGER NOT NULL DEFAULT 1,
    damage INTEGER NOT NULL DEFAULT 0,
    pending REAL NOT NULL DEFAULT 0,
    last_tick INTEGER NOT NULL DEFAULT 0,
    UNIQUE(ward, name)
);
CREATE TABLE IF NOT EXISTS members(
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL,
    type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'home',   -- home | guard | attack | hospital
    territory_id INTEGER,
    attack_id INTEGER,
    until INTEGER
);
CREATE INDEX IF NOT EXISTS ix_members_owner ON members(owner_id);
CREATE TABLE IF NOT EXISTS member_seq(last INTEGER NOT NULL);     -- eng katta ishlatilgan raqam: ketgan odamning raqami boshqaga berilmaydi
CREATE TABLE IF NOT EXISTS attacks(
    id INTEGER PRIMARY KEY,
    attacker_id INTEGER NOT NULL,
    defender_id INTEGER,
    territory_id INTEGER NOT NULL,
    arrive_at INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    help_requested INTEGER NOT NULL DEFAULT 0,
    help_ordered INTEGER NOT NULL DEFAULT 0,
    b_eski INTEGER NOT NULL DEFAULT 0,
    b_kocha INTEGER NOT NULL DEFAULT 0,
    b_kuchli INTEGER NOT NULL DEFAULT 0,
    created INTEGER
);
CREATE TABLE IF NOT EXISTS raids(
    id INTEGER PRIMARY KEY,
    units TEXT NOT NULL,          -- {"talaba": 3, "bezori": 2}
    home TEXT NOT NULL,           -- qaysi ko'chadan quvilgan
    by_uid INTEGER NOT NULL,      -- kim quvgan
    at INTEGER NOT NULL,          -- yo'lga chiqish vaqti
    target INTEGER,
    territory_id INTEGER,
    arrive_at INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0,
    result TEXT,                  -- def | loot | gone
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS heroes(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    key TEXT NOT NULL,                       -- data.HEROES
    atk INTEGER NOT NULL DEFAULT 0, hp INTEGER NOT NULL DEFAULT 0, def INTEGER NOT NULL DEFAULT 0, lead INTEGER NOT NULL DEFAULT 0,
    weapon TEXT NOT NULL DEFAULT '', armor TEXT NOT NULL DEFAULT '', charm TEXT NOT NULL DEFAULT '',   -- data.ARTIFACTS
    fed_until INTEGER NOT NULL,
    told INTEGER NOT NULL DEFAULT 0,         -- ochligi aytildi
    status TEXT NOT NULL DEFAULT 'home',     -- home | guard | attack | border | rest
    territory_id INTEGER, attack_id INTEGER,
    until INTEGER NOT NULL DEFAULT 0,        -- rest tugashi
    created INTEGER NOT NULL,
    UNIQUE(user_id, key)
);
CREATE TABLE IF NOT EXISTS hero_items(user_id INTEGER NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id, key));
CREATE TABLE IF NOT EXISTS girls(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    key TEXT NOT NULL,                       -- data.GIRLS
    territory_id INTEGER,                    -- ishlatilmaydi: qizlar endi hududga qo'yilmaydi
    created INTEGER NOT NULL,
    UNIQUE(user_id, key)
);
DROP TRIGGER IF EXISTS girls_home;
DROP INDEX IF EXISTS ix_girls_street;
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS police(
    id INTEGER PRIMARY KEY,
    attack_id INTEGER,
    territory_id INTEGER,
    deadline INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0,
    members TEXT NOT NULL,      -- xavf ostidagi a'zolar id lari (JSON)
    fled TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS quotes(      -- o'yinchi ko'rgan chegirmali narx
    user_id INTEGER NOT NULL,
    pack TEXT NOT NULL,
    price INTEGER NOT NULL,
    at INTEGER NOT NULL,
    PRIMARY KEY(user_id, pack)
);
CREATE TABLE IF NOT EXISTS orders(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    pack TEXT NOT NULL,
    price INTEGER NOT NULL,       -- 0 = admin sovg'asi
    status TEXT NOT NULL DEFAULT 'pending',   -- pending | approved | rejected
    file_id TEXT,                 -- chek rasmi / fayli
    file_type TEXT,               -- photo | document
    created INTEGER,
    decided_by INTEGER,
    decided_at INTEGER
);
CREATE TABLE IF NOT EXISTS counters(
    user_id INTEGER NOT NULL,
    period TEXT NOT NULL,         -- d:2026-12-23 | w:2026-52 | all
    event TEXT NOT NULL,
    n INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(user_id, period, event)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS night_votes(
    night INTEGER NOT NULL,
    act INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    opt INTEGER NOT NULL,
    PRIMARY KEY(night, act, user_id)
);
CREATE TABLE IF NOT EXISTS claims(
    user_id INTEGER NOT NULL,
    key TEXT NOT NULL,
    PRIMARY KEY(user_id, key)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS missions(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    key TEXT NOT NULL,
    until INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS invasion(
    id INTEGER PRIMARY KEY,
    city TEXT NOT NULL,
    don TEXT NOT NULL,
    units TEXT NOT NULL,          -- {"talaba": 40, ...}
    power INTEGER NOT NULL,
    created INTEGER NOT NULL,
    arrive_at INTEGER NOT NULL,
    warned INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0,
    result TEXT                   -- win | lose | off (bekor qilingan, izi qolmaydi) | undone (eski versiyada qaytarilgan: kitobda turibdi)
);
CREATE TABLE IF NOT EXISTS inv_undo(          -- oxirgi bosqin nimani o'zgartirgani: bekor qilish uchun
    inv_id INTEGER PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inv_msgs(          -- bosqin haqida yuborilgan xabarlar: bekor qilinsa, o'chiriladi
    inv_id INTEGER NOT NULL,
    chat TEXT NOT NULL,
    mid INTEGER NOT NULL,
    at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_inv_msgs ON inv_msgs(inv_id, chat);
CREATE TABLE IF NOT EXISTS outbox(            -- hali yetib bormagan xabarlar (msg.py): bot o'chib qolsa, keyingi yonganda ketadi
    id INTEGER PRIMARY KEY,
    chat TEXT NOT NULL,           -- '' — guruhga jang hikoyasi: bir nechtasi bitta xabar bo'lib ketadi
    text TEXT NOT NULL,
    more TEXT NOT NULL,           -- tugmalar va qo'shimchalar
    inv_id INTEGER NOT NULL,      -- qaysi bosqin haqida (0 — aloqasi yo'q)
    at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS keep(              -- o'yinchining tugallanmagan ishi: javob kutilayotgan savol, poyga, ko'cha voqeasi (keep.py)
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,           -- state | form | race | scene
    data TEXT NOT NULL,
    PRIMARY KEY(user_id, kind)
);
CREATE TABLE IF NOT EXISTS market(
    territory_id INTEGER PRIMARY KEY,
    seller INTEGER NOT NULL,
    price INTEGER NOT NULL,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sales(             -- bo'lib o'tgan savdolar: kunlik limit va shubhali savdoni topish uchun
    id INTEGER PRIMARY KEY,
    day TEXT NOT NULL,
    at INTEGER NOT NULL,
    territory_id INTEGER NOT NULL,
    seller INTEGER NOT NULL,
    buyer INTEGER NOT NULL,
    price INTEGER NOT NULL,
    value INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sales_day ON sales(day);
CREATE TABLE IF NOT EXISTS bank(
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,           -- loan | dep
    amount INTEGER NOT NULL,      -- olingan yoki qo'yilgan pul
    due INTEGER NOT NULL,         -- qolgan qarz yoki muddat oxirida beriladigan pul
    at INTEGER NOT NULL,
    until INTEGER NOT NULL,       -- muddat (kechikkan kreditda — keyingi undirish vaqti)
    fine INTEGER NOT NULL DEFAULT 0,
    told INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(user_id, kind)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS news(
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    text TEXT NOT NULL,
    at INTEGER NOT NULL,
    sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS quiz_q(
    id INTEGER PRIMARY KEY,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS custom_emoji(
    emoji TEXT PRIMARY KEY,
    custom_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS badges(
    key TEXT PRIMARY KEY,                    -- premium belgida custom_emoji_id, oddiysida emojining o'zi
    emoji TEXT NOT NULL,
    custom_id TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS book(              -- mavsum kitobi uchun voqealar (yangi mavsumda ham o'chmaydi)
    id INTEGER PRIMARY KEY,
    season INTEGER NOT NULL,
    at INTEGER NOT NULL,
    kind TEXT NOT NULL,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS don_log(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    gang TEXT NOT NULL,
    season INTEGER NOT NULL DEFAULT 1,
    since INTEGER NOT NULL,
    until INTEGER
);
CREATE TABLE IF NOT EXISTS season_results(
    season INTEGER NOT NULL,
    kind TEXT NOT NULL,           -- top | don | ally | kill | capture | arena
    place INTEGER NOT NULL,
    user_id INTEGER,
    gang TEXT NOT NULL,
    val TEXT NOT NULL,
    ended INTEGER NOT NULL,
    PRIMARY KEY(season, kind, place)
);
CREATE TABLE IF NOT EXISTS promo(
    code TEXT PRIMARY KEY COLLATE NOCASE,
    yuan INTEGER NOT NULL,
    food INTEGER NOT NULL,
    uses_left INTEGER NOT NULL,
    created INTEGER
);
CREATE TABLE IF NOT EXISTS referrals(
    user_id INTEGER PRIMARY KEY,
    inviter INTEGER NOT NULL,
    rewarded INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS spies(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    territory_id INTEGER NOT NULL,
    kind TEXT NOT NULL,           -- own | pro
    text TEXT NOT NULL,           -- hisobot ('' — ushlangan)
    at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS kisaki_deals(
    user_id INTEGER PRIMARY KEY,
    state TEXT NOT NULL,             -- offer | in | no | late
    at INTEGER NOT NULL,
    got INTEGER NOT NULL DEFAULT 0   -- nechta yuk oldi
);
CREATE TABLE IF NOT EXISTS kisaki_msgs(
    user_id INTEGER NOT NULL,
    msg_id INTEGER NOT NULL,
    del_at INTEGER NOT NULL,         -- shu vaqtda o'chiriladi
    offer INTEGER NOT NULL DEFAULT 0, -- 1 — taklif xabari
    PRIMARY KEY(user_id, msg_id)
);
CREATE TABLE IF NOT EXISTS kisaki_jobs(
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    territory_id INTEGER NOT NULL,
    at INTEGER NOT NULL,
    sent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS alliances(
    cid INTEGER PRIMARY KEY,        -- egasi (qo'mondon)
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    photo TEXT NOT NULL DEFAULT '', -- Telegram file_id
    motto TEXT NOT NULL DEFAULT '',
    open INTEGER NOT NULL DEFAULT 1, -- 1 — istagan yangi sardor qo'shiladi, 0 — faqat egasining do'stlari
    at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS ally_out(
    cid INTEGER NOT NULL,           -- qaysi ittifoqdan
    user_id INTEGER NOT NULL,       -- kim chiqqan yoki chiqarilgan
    at INTEGER NOT NULL,
    PRIMARY KEY(cid, user_id)
);
CREATE TABLE IF NOT EXISTS casino(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    day TEXT NOT NULL,
    n INTEGER NOT NULL,              -- shu kungi nechanchi o'yini
    game TEXT NOT NULL,
    pick TEXT NOT NULL,
    stake INTEGER NOT NULL,
    win INTEGER NOT NULL,
    data TEXT NOT NULL,              -- mini ilova ko'rsatadigan holat
    at INTEGER NOT NULL,
    UNIQUE(user_id, day, n)
);
CREATE INDEX IF NOT EXISTS ix_casino_day ON casino(day);
CREATE TABLE IF NOT EXISTS gifts(             -- o'yinli sovg'alar
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    yuan INTEGER NOT NULL,
    food INTEGER NOT NULL,
    xp INTEGER NOT NULL,
    until INTEGER NOT NULL,
    by_uid INTEGER NOT NULL,
    at INTEGER NOT NULL,
    done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS gift_wins(         -- kim olgan va qaysi qurilmadan
    gift_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    dev TEXT NOT NULL,               -- telefonning tasodifiy raqami (0 — aniqlanmadi)
    look TEXT NOT NULL,              -- modeli va sozlamalarining qisqa kodi
    model TEXT NOT NULL DEFAULT '',  -- telefon nomi (LGE_LM_Q510N)
    at INTEGER NOT NULL,
    PRIMARY KEY(gift_id, user_id)
);
CREATE TABLE IF NOT EXISTS devices(           -- qaysi akkaunt qaysi telefondan kirgan
    user_id INTEGER NOT NULL,
    dev TEXT NOT NULL,
    look TEXT NOT NULL,
    model TEXT NOT NULL DEFAULT '',
    at INTEGER NOT NULL,
    PRIMARY KEY(user_id, dev, look)
);
CREATE INDEX IF NOT EXISTS ix_devices_dev ON devices(dev);
CREATE INDEX IF NOT EXISTS ix_devices_look ON devices(look);
CREATE TABLE IF NOT EXISTS gift_twins(        -- bitta qurilmadagi akkauntlar juftligi (a<b)
    a INTEGER NOT NULL,
    b INTEGER NOT NULL,
    sure INTEGER NOT NULL,           -- 1 — aynan bitta telefon, 0 — o'xshash
    at INTEGER NOT NULL,
    PRIMARY KEY(a, b)
);
CREATE TABLE IF NOT EXISTS device_ok(         -- admin «tekshirdim» deb yopgan qurilmalar
    key TEXT PRIMARY KEY,            -- device.key()
    users TEXT NOT NULL,             -- o'sha paytdagi akkauntlar (json). Yangisi qo'shilsa, qurilma yana chiqadi
    sure INTEGER NOT NULL,
    by_uid INTEGER NOT NULL,         -- qaysi admin yopgan
    at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pending(
    user_id INTEGER PRIMARY KEY,  -- havola orqali kirgan, lekin hali obuna/ro'yxatdan o'tmagan
    payload TEXT NOT NULL,
    at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS flow(              -- kuzatuv: soatma-soat kim, qayerdan, qancha
    user_id INTEGER NOT NULL,
    hour INTEGER NOT NULL,
    src TEXT NOT NULL,
    yin INTEGER NOT NULL DEFAULT 0,
    yout INTEGER NOT NULL DEFAULT 0,
    fin INTEGER NOT NULL DEFAULT 0,
    fout INTEGER NOT NULL DEFAULT 0,
    xp INTEGER NOT NULL DEFAULT 0,
    goods INTEGER NOT NULL DEFAULT 0,     -- qo'shilgan jangchi va mototsikllar qiymati
    n INTEGER NOT NULL DEFAULT 0,         -- necha marta foyda ko'rgan
    PRIMARY KEY(user_id, hour, src)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS snap(              -- kuzatuv: soatma-soat o'yinchi holati
    user_id INTEGER NOT NULL,
    hour INTEGER NOT NULL,
    worth INTEGER NOT NULL,
    money INTEGER NOT NULL,
    people INTEGER NOT NULL,
    power INTEGER NOT NULL,
    xp INTEGER NOT NULL,
    streets INTEGER NOT NULL,
    rate INTEGER NOT NULL,                -- hududlarining soatlik daromadi (shu soatdagi eng kattasi)
    PRIMARY KEY(user_id, hour)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS signals(
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    key TEXT NOT NULL,
    level TEXT NOT NULL,
    user_id INTEGER NOT NULL DEFAULT 0,
    src TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL,
    trace TEXT NOT NULL DEFAULT '',
    n INTEGER NOT NULL DEFAULT 1,
    at INTEGER NOT NULL,
    last INTEGER NOT NULL,
    yuan INTEGER NOT NULL DEFAULT 0,      -- ortiqcha olingan
    food INTEGER NOT NULL DEFAULT 0,
    took_yuan INTEGER NOT NULL DEFAULT 0, -- qaytarib olingan
    took_food INTEGER NOT NULL DEFAULT 0,
    done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS locks(
    user_id INTEGER NOT NULL,             -- 0 = hamma uchun
    src TEXT NOT NULL,
    until INTEGER NOT NULL DEFAULT 0,     -- 0 = admin ochguncha
    PRIMARY KEY(user_id, src)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS staff_acts(    -- yordamchi adminlar qilgan ishlar (acts.py)
    id INTEGER PRIMARY KEY,
    uid INTEGER NOT NULL,
    kind TEXT NOT NULL,
    ref TEXT NOT NULL DEFAULT '',         -- o'yinchi ID si, promokod, bosqin raqami yoki oldingi mavzular
    name TEXT NOT NULL DEFAULT '',
    info TEXT NOT NULL DEFAULT '',        -- quizda kimga qancha berilgani
    created INTEGER NOT NULL,
    undone INTEGER NOT NULL DEFAULT 0     -- 1 bekor qilingan, 2 mukofoti ham qaytarib olingan, 3 o'tgan mavsumniki
);
CREATE TABLE IF NOT EXISTS admin_log(
    id INTEGER PRIMARY KEY,
    admin_id INTEGER,
    text TEXT,
    created INTEGER
);
"""

INDEXES = """
CREATE INDEX IF NOT EXISTS ix_members_status ON members(status, until);
CREATE INDEX IF NOT EXISTS ix_members_terr ON members(territory_id, status);
CREATE INDEX IF NOT EXISTS ix_members_attack ON members(attack_id);
CREATE INDEX IF NOT EXISTS ix_book ON book(season, at);
CREATE INDEX IF NOT EXISTS ix_terr_owner ON territories(owner_id);
CREATE INDEX IF NOT EXISTS ix_attacks_done ON attacks(done, arrive_at);
CREATE INDEX IF NOT EXISTS ix_attacks_att ON attacks(attacker_id, created);
CREATE INDEX IF NOT EXISTS ix_attacks_def ON attacks(defender_id, created);
CREATE INDEX IF NOT EXISTS ix_members_own_st ON members(owner_id, status, type);
CREATE INDEX IF NOT EXISTS ix_members_inv ON members(invasion_id);
CREATE INDEX IF NOT EXISTS ix_attacks_terr ON attacks(territory_id, done);
CREATE INDEX IF NOT EXISTS ix_spies ON spies(user_id, id);
CREATE INDEX IF NOT EXISTS ix_police ON police(done, attack_id);
CREATE INDEX IF NOT EXISTS ix_flow_hour ON flow(hour);
CREATE INDEX IF NOT EXISTS ix_snap_hour ON snap(hour);
CREATE INDEX IF NOT EXISTS ix_signals ON signals(done, key);
CREATE INDEX IF NOT EXISTS ix_missions ON missions(done, until);
"""


MIGRATIONS = [
    ("orders", "extended", "INTEGER NOT NULL DEFAULT 1"),      # 0 — pack muddati ichida qayta olingan: faqat mukofoti berilgan
    ("don_log", "war_days", "INTEGER NOT NULL DEFAULT 0"),      # taxtni ushlab turgan urush kunlari
    ("don_log", "war_last", "TEXT NOT NULL DEFAULT ''"),
    ("don_log", "real_at", "INTEGER NOT NULL DEFAULT 0"),       # haqiqiy Don bo'lgan vaqti
    ("players", "food", "REAL NOT NULL DEFAULT 0"),
    ("players", "food_tick", "INTEGER NOT NULL DEFAULT 0"),
    ("territories", "food_pending", "REAL NOT NULL DEFAULT 0"),
    ("territories", "x2_yuan", "REAL NOT NULL DEFAULT 0"),     # to'plangan daromadning x2 voqeasidan kelgan qismi (game.settle)
    ("territories", "x2_food", "REAL NOT NULL DEFAULT 0"),
    ("players", "beds", "INTEGER NOT NULL DEFAULT 2"),
    ("territories", "barricade_level", "INTEGER NOT NULL DEFAULT 0"),
    ("territories", "barricade_hp", "REAL NOT NULL DEFAULT 0"),
    ("players", "vip_until", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "vip_daily", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "xp", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "week_xp", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "streak", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "streak_day", "TEXT NOT NULL DEFAULT ''"),
    ("players", "shield_until", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "tr_atk", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "tr_def", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "arena", "INTEGER NOT NULL DEFAULT 1000"),
    ("players", "mute", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "menu_old", "INTEGER NOT NULL DEFAULT 0"),       # 1 — eski rejim: hamma tugma bosh menyuning o'zida
    ("players", "badge", "TEXT NOT NULL DEFAULT ''"),
    ("players", "medals", "TEXT NOT NULL DEFAULT ''"),
    ("players", "last_seen", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "free_capture_at", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "homeless_since", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "comeback_at", "INTEGER NOT NULL DEFAULT 0"),
    ("territories", "open", "INTEGER NOT NULL DEFAULT 0"),
    ("territories", "shield_until", "INTEGER NOT NULL DEFAULT 0"),
    ("members", "mission_id", "INTEGER"),
    ("members", "secret", "INTEGER NOT NULL DEFAULT 0"),        # 1 — Kisaki bergan odam: reytingda ko'rinmaydi
    ("attacks", "result", "TEXT"),
    ("attacks", "dead", "INTEGER NOT NULL DEFAULT 0"),
    ("invasion", "opts", "TEXT NOT NULL DEFAULT ''"),           # {"bike": "kuchli", "home": 1, "streets": -1, "loot": 1}
    ("invasion", "fight", "INTEGER NOT NULL DEFAULT 0"),         # chegaradagi jang qachon tugaydi (0 — hali boshlanmagan)
    ("heroes", "agi", "INTEGER NOT NULL DEFAULT 0"),
    ("heroes", "iq", "INTEGER NOT NULL DEFAULT 0"),
    ("heroes", "weak_until", "INTEGER NOT NULL DEFAULT 0"),
    ("heroes", "zan", "INTEGER NOT NULL DEFAULT 0"),             # Zankuro bilan jangda necha marta yiqilgan (data.ZAN_KILL)
    ("players", "nerf", "TEXT NOT NULL DEFAULT ''"), ("players", "nerf_until", "INTEGER NOT NULL DEFAULT 0"),
    ("attacks", "alias", "TEXT NOT NULL DEFAULT ''"),         # Kisaki sherigi: jangda ko'rinadigan soxta to'da nomi
    ("players", "paid_yuan", "INTEGER NOT NULL DEFAULT 0"),       # packdan kelib hali sarflanmagan yuan: kazinoda tikilmaydi
    ("promo", "by_uid", "INTEGER NOT NULL DEFAULT 0"),          # kodni ochgan admin
    ("kisaki_deals", "bikes", "INTEGER NOT NULL DEFAULT 0"),   # Kisaki bergan mototsikllar: ketayotganda shunchasini olib ketadi
    ("casino", "code", "TEXT NOT NULL DEFAULT ''"),            # mini ilovadagi bitta tikishning kodi: havola ikki marta ishlamaydi
    ("gift_wins", "model", "TEXT NOT NULL DEFAULT ''"),
    ("attacks", "kis", "INTEGER NOT NULL DEFAULT 0"),            # Kisaki hujumi (sherik nishonni jangdan keyin biladi): 1 — egasiga odatdagi xabar, 2 — egasi bilmaydi, 3 — aldoq (odam soni oshirib aytiladi)
    ("kisaki_deals", "alias", "TEXT NOT NULL DEFAULT ''"),
    ("kisaki_jobs", "foe", "INTEGER NOT NULL DEFAULT 0"),      # 0 — nishon Don; aks holda rad etgan sardor raqami
    ("kisaki_jobs", "units", "TEXT NOT NULL DEFAULT ''"),      # shu vazifaga kim boradi: {tur: soni}; bo'sh — uydagi hamma odam
    ("attacks", "fight", "INTEGER NOT NULL DEFAULT 0"),          # jang qachon tugaydi (0 — hali yo'lda yoki kutyapti)
    ("territories", "special", "INTEGER NOT NULL DEFAULT 0"),    # 1 = Don qarorgohi
    ("members", "invasion_id", "INTEGER"),
    ("players", "title", "TEXT NOT NULL DEFAULT ''"),
    ("players", "media_type", "TEXT NOT NULL DEFAULT ''"),       # photo | video | animation
    ("players", "media_id", "TEXT NOT NULL DEFAULT ''"),
    ("players", "photo_until", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "video_until", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "sub_until", "INTEGER NOT NULL DEFAULT 0"),      # VIP obuna (nomni bepul almashtirish)
    ("players", "renames", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "renamed_at", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "premium_off", "INTEGER NOT NULL DEFAULT 0"),    # VIP o'yinchi premium emojini o'chirgan
    ("territories", "tier", "INTEGER NOT NULL DEFAULT 0"),       # 1–4; 0 — hali belgilanmagan
    ("raids", "kind", "TEXT NOT NULL DEFAULT 'npc'"),            # npc — quvilgan mahalliy to'da, adm — admin yuborgan bezorilar, qamal — raqib to'da, kis — Kisaki yuborgan
    ("raids", "stage", "TEXT NOT NULL DEFAULT ''"),             # adm: go — yo'lda, clash — jang kutilyapti, hold — ko'chani egallab yuribdi
    ("raids", "until", "INTEGER NOT NULL DEFAULT 0"),           # adm: clash vaqti
    ("raids", "hold_until", "INTEGER NOT NULL DEFAULT 0"),      # adm: shu vaqtgacha quvilmasa, ko'cha egasiz qoladi
    ("raids", "warned", "INTEGER NOT NULL DEFAULT 0"),
    ("territories", "npc", "INTEGER NOT NULL DEFAULT 100"),
    ("territories", "garrison", "TEXT NOT NULL DEFAULT ''"),       # Don hududini egallagan bosqinchi: {"inv", "don", "city", "units"}
    ("players", "hero_rolls", "INTEGER NOT NULL DEFAULT 0"),     # premium personajni aylantirish huquqi
    ("girls", "lvl", f"INTEGER NOT NULL DEFAULT {GIRL_MAX}"),     # darajasi. Daraja qo'shilmasidan oldin olinganlar to'liq foizida qoladi, yangisi 1 dan boshlanadi (girls.roll)
    ("players", "girl_rolls", "INTEGER NOT NULL DEFAULT 0"),     # support girl'ni aylantirish huquqi
    ("players", "motto", "TEXT NOT NULL DEFAULT ''"),            # sardor shiori (VIP vaqtida ko'rinadi)
    ("players", "boss", "INTEGER NOT NULL DEFAULT 0"),           # ♾ cheksiz rejim: pul tugamaydi, reytinglarda ko'rinmaydi (boss.py)
    ("players", "save", "INTEGER NOT NULL DEFAULT 0"),           # support girl'lar bergan xarajat chegirmasi, %
    ("territories", "weak_pct", "INTEGER NOT NULL DEFAULT 0"),    # razvedka zaiflashtirgan himoya, %
    ("territories", "weak_until", "INTEGER NOT NULL DEFAULT 0"),      # egasiz ko'chadagi mahalliy to'daning qolgan foizi
    ("players", "energy", "INTEGER NOT NULL DEFAULT 12"),
    ("players", "energy_at", "INTEGER NOT NULL DEFAULT 0"),
    ("players", "safe", "INTEGER NOT NULL DEFAULT 0"),           # safedagi pul — reyting va profilda ko'rinmaydi
    ("players", "pack_shield", "INTEGER NOT NULL DEFAULT 0"),    # Oltin pack himoyasi: shield_until ning shu packdan keyingi qiymati
    ("players", "shield_base", "INTEGER NOT NULL DEFAULT 0"),    # packdan oldingi (yangilar) himoyasi
    ("players", "street_pass", "INTEGER NOT NULL DEFAULT 0"),    # packdan kelgan, hali olinmagan 1-toifa ko'chalar
    ("players", "spy_pass", "INTEGER NOT NULL DEFAULT 0"),       # «Josuslar ustasi» packidan qolgan maxsus josuslar
    ("players", "loan_ban", "INTEGER NOT NULL DEFAULT 0"),       # qarzini qaytarmagan: shu vaqtgacha kredit berilmaydi
    ("bank", "late", "INTEGER NOT NULL DEFAULT 0"),              # kredit muddati o'tgan vaqt (0 — hali o'tmagan)
    ("players", "stock", "INTEGER NOT NULL DEFAULT 0"),          # ombordagi oziq — to'da yemaydi
    ("players", "face_id", "TEXT NOT NULL DEFAULT ''"),          # komiksdagi rasmi (Telegram fayli, faces.py)
    ("players", "face_at", "INTEGER NOT NULL DEFAULT 0"),        # qachon qo'ygan
    ("players", "face_ok", "INTEGER NOT NULL DEFAULT 0"),        # admin ko'rib chiqqan
    ("players", "ban_at", "INTEGER NOT NULL DEFAULT 0"),         # bloklangan vaqti (bans.py)
    ("players", "ban_by", "INTEGER NOT NULL DEFAULT 0"),         # kim bloklagan
    ("players", "ban_why", "TEXT NOT NULL DEFAULT ''"),          # sababi: bans.WHY kaliti yoki admin yozgan matn
    ("players", "ban_until", "INTEGER NOT NULL DEFAULT 0"),      # qachongacha (0 — doimiy)
]


async def init(path: str):
    global conn, PATH, _turn, _owner
    PATH, _turn, _owner = path, asyncio.Lock(), None
    conn = await aiosqlite.connect(path, factory=_Conn)
    conn.row_factory = aiosqlite.Row
    # ko'p o'yinchi uchun: yozish tezroq, o'qish bilan to'qnashmaydi
    await conn.execute("PRAGMA journal_mode=WAL")
    await conn.execute("PRAGMA synchronous=NORMAL")
    await conn.execute("PRAGMA busy_timeout=5000")
    await conn.executescript(SCHEMA)
    for table, col, ddl in MIGRATIONS:  # eski bazaga yangi ustunlarni qo'shish
        async with conn.execute(f"PRAGMA table_info({table})") as cur:
            cols = [r[1] for r in await cur.fetchall()]
        if col not in cols:
            await conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
    await conn.executescript(INDEXES)
    await conn.executemany("INSERT OR IGNORE INTO territories(ward, name) VALUES(?, ?)", STREETS + FAMOUS)
    if await val("SELECT 1 FROM territories WHERE special=1"):
        await conn.execute("UPDATE territories SET ward=?, name=? WHERE special=1", DON_STREET)
    else:
        await conn.execute("INSERT INTO territories(ward, name, level, special) VALUES(?, ?, 5, 1)", DON_STREET)
    await fill_tiers()
    # birinchi marta zaxira bilan boshlanadi: eski yozuvlarda qolgan raqamlar ham takrorlanmasin
    await conn.execute("INSERT INTO member_seq(last) SELECT (SELECT COALESCE(MAX(id), 0) FROM members)+100000 WHERE NOT EXISTS (SELECT 1 FROM member_seq)")
    await conn.commit()
    EVENTS.clear()
    _fresh.clear()
    _after.clear()
    await _install_watch()
    BOSS.clear()
    BOSS.update([r["user_id"] for r in await all("SELECT user_id FROM players WHERE boss=1")])


async def fill_tiers():
    rows = await all("SELECT id, ward, name, special FROM territories WHERE tier=0")
    await many("UPDATE territories SET tier=? WHERE id=?", [(1 if r["special"] else tier_of(r["ward"], r["name"]), r["id"]) for r in rows])


async def close():
    global conn
    if conn:
        async with hold():          # boshlangan yozuv oxiriga yetsin
            pass
        await conn.close()
        conn = None


async def one(q: str, *args):
    with _busy():
        async with conn.execute(q, args) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None


async def all(q: str, *args):
    with _busy():
        async with conn.execute(q, args) as cur:
            rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def val(q: str, *args):
    with _busy():
        async with conn.execute(q, args) as cur:
            row = await cur.fetchone()
    return row[0] if row else None


async def change(q: str, *args) -> int:
    """UPDATE/DELETE: o'zgargan qatorlar sonini qaytaradi."""
    async with hold():
        with _busy():
            return (await conn.execute(q, _tag(args))).rowcount


async def many(q: str, rows):
    async with hold():
        with _busy():
            await conn.executemany(q, _tag(rows, _Rows))


async def run(q: str, *args) -> int:
    async with hold():
        with _busy():
            return (await conn.execute(q, _tag(args))).lastrowid


async def get_setting(key: str, default=""):
    v = await val("SELECT value FROM settings WHERE key=?", key)
    return default if v is None else v


async def set_setting(key: str, value):
    await run("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", key, str(value))


def _copy(src, dst):
    a, b = sqlite3.connect(src, timeout=30), sqlite3.connect(dst)
    try:
        a.backup(b)
    finally:
        b.close()
        a.close()


_copying = asyncio.Lock()       # bir vaqtda bitta nusxa olinadi


async def backup(path: str):
    """Bazaning yaxlit nusxasi (bot ishlab turganda ham xavfsiz). Alohida ulanishdan olinadi: o'yin ulanishida yozuv ketayotgan paytda
    nusxa olish uni abadiy osiltirib qo'yadi. Eski nusxa yangisi tayyor bo'lgandagina almashadi."""
    new = path + ".new"
    async with _copying:
        if os.path.exists(new):
            os.remove(new)
        if PATH == ":memory:":
            async with hold():
                await conn.commit()
                target = sqlite3.connect(new, check_same_thread=False)
                try:
                    await conn.backup(target)
                finally:
                    target.close()
        else:
            await asyncio.to_thread(_copy, PATH, new)
        os.replace(new, path)
