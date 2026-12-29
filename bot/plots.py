"""🎬 Bosqin ssenariylari: har bosqinda boshqa voqea, dialog va burilish.

Bitta bosqinda ikkita ssenariy ketadi: chegara ochiqligida birinchisi (plots_a.txt), yopilgach ikkinchisi (plots_b.txt), har biri besh sahna.
Kelish, to'siqning qulashi, oxirgi chaqiriq va so'nggi zarba boblari plots_core.txt dagi variantlardan olinadi.
Hammasi bir martadan chiqib bo'lmaguncha hech biri takrorlanmaydi. Ssenariylar jang natijasiga ta'sir qilmaydi va uni oldindan aytmaydi.

Fayl tuzilishi: «@ Ssenariy nomi», keyin beshta «# Bob sarlavhasi» va matni. Yangi ssenariy qo'shish uchun shu tartibda faylga yozish kifoya.
Matndagi {chief}, {h1}, {don} kabi nomlarni saga.facts() to'ldiradi."""
import json
import random
import re
from pathlib import Path

from . import db

SLOT_A = {1: 0, 3: 1, 5: 2, 6: 3, 7: 4}                # bob (0 dan) → sahna
SLOT_B = {10: 0, 11: 1, 12: 2, 13: 3, 14: 4}
CORE = {0: "kelish", 2: "boshlanish", 4: "yakka", 8: "chaqiriq", 9: "yopildi", 10: "kuchlar", 15: "bo'ron", 16: "bo'ron", 17: "so'nggi"}


def read(name) -> dict:
    """{ssenariy nomi: [(sarlavha, matn), ...]}"""
    out = {}
    for part in re.split(r"(?m)^@ ", (Path(__file__).parent / name).read_text("utf-8"))[1:]:
        head, body = part.split("\n", 1)
        out[head.strip()] = [(t.strip(), x.strip()) for t, x in (s.split("\n", 1) for s in re.split(r"(?m)^#(?: |$)", body)[1:])]
    return out


A, B, SHARED = read("plots_a.txt"), read("plots_b.txt"), read("plots_core.txt")


def draw(pool, used):
    """Hali chiqmagan bittasi. Hammasi chiqib bo'lgan bo'lsa, davra boshidan (oxirgi chiqqani darrov takrorlanmaydi)."""
    left = [x for x in pool if x not in used]
    if not left:
        last = used[-1:]
        used.clear()
        left = [x for x in pool if x not in last] or list(pool)
    used.append(random.choice(left))
    return used[-1]


async def choose() -> dict:
    """Yangi bosqin ssenariysi. «a» bo'sh bo'lsa — eng birinchi, klassik hikoya (saga.OPEN/SEALED): u ham davrada bir marta chiqadi."""
    used = json.loads(await db.get_setting("saga_used") or "{}")
    a = draw([*A, ""], used.setdefault("a", [""]))
    b = draw([*B], used.setdefault("b", [])) if a else ""
    core = {str(n): draw(range(len(SHARED[k])), used.setdefault(k, [])) for n, k in CORE.items()} if a else {}
    await db.set_setting("saga_used", json.dumps(used))
    return {"a": a, "b": b, "core": core}


def scene(n, plot, late=0):
    """n-bobning (sarlavhasi, matni). None — klassik hikoyadagisi chiqadi (yordam kech kelgan bo'lsa ham)."""
    if not plot or not plot.get("a") or late and n < 9:
        return None
    for slots, pool, name in ((SLOT_A, A, plot["a"]), (SLOT_B, B, plot["b"])):
        if n in slots and len(pool.get(name, ())) > slots[n]:
            title, text = pool[name][slots[n]]
            return title if slots[n] or title == name else f"{name}. {title}", text
    texts = SHARED.get(CORE.get(n), ())
    return texts[plot["core"].get(str(n), 0) % len(texts)] if texts and n != 10 else None


def powers(plot) -> str:
    """Skillar ro'yxati oldidagi gap."""
    x = SHARED["kuchlar"]
    return x[plot["core"].get("10", 0) % len(x)][1]


def polish(text, people) -> str:
    """Gap boshidagi kichik harf (nom o'rniga «yonidagi do'sti» tushganda) tuzatiladi; odam kam bo'lsa, «yuzlab» deyilmaydi."""
    text = re.sub(r"(?m)(^(?:— )?|(?<!\.\.)(?<=[.!?]) )((?:<b>)?)([a-z])", lambda m: m[1] + m[2] + m[3].upper(), text)
    return text if people >= 200 else text.replace("yuzlab", "o'nlab").replace("Yuzlab", "O'nlab")
