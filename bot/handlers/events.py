"""🧠 Quiz va 📰 kanal yangiliklari: admin buyruqlari va sahifalari."""
import html
import json

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, PollAnswer

from .. import acts, db, game, news, quiz, staff
from ..chats import CHATS, sign
from ..config import ADMIN_IDS, BOT_LINK
from ..data import *  # noqa: F401,F403
from ..msg import size
from ..ui import Admin, alert, grid, kb, show

router = Router()
is_admin = F.from_user.id.in_(ADMIN_IDS)
can_quiz, can_ask, can_news = staff.Can("quiz"), staff.Can("ask"), staff.Can("news")
esc = lambda s: html.escape(str(s), quote=False)


# ------------------------------------------------------------------ quiz
@router.poll_answer()
async def on_answer(ans: PollAnswer):
    await quiz.answer(ans.poll_id, ans.user, ans.option_ids, getattr(ans, "option_persistent_ids", None) or ())


@router.message(can_quiz, Command("quiz"))
async def cmd_quiz(msg: Message, command: CommandObject, state: FSMContext):
    await state.clear()
    arg = (command.args or "").strip().lower()
    if arg in ("stop", "stop!", "toxtat", "to'xtat"):
        on = quiz.stop()
        if on:
            await acts.did(msg.bot, msg.from_user.id, "stop")
        await msg.reply("🧠 Quiz to'xtatildi, natijalar hisoblanmoqda." if on else "Hozir quiz ketmayapti.")
        return
    if not arg.isdecimal() or not 1 <= int(arg) <= QUIZ_MAX:
        await msg.reply(f"🧠 Nechta savol bo'lsin? Masalan: <code>/quiz 10</code> (1–{QUIZ_MAX})\nTo'xtatish: <code>/quiz stop</code>")
        return
    if staff.mode(msg.from_user.id, "adm_quizgo:1") == staff.ASKS:       # ruxsat bilan ishlaydigan yordamchi: so'rov paneldagi tugma orqali ketadi
        await msg.reply("🧠 Quizni shaxsiy chatda /admin → 🧠 Quiz orqali boshlang: bosh adminga ruxsat so'rovi boradi.")
        return
    here, home = msg.chat.type == "private", quiz.group_id()
    chat = home if here else msg.chat.id
    if not here and msg.from_user.id not in ADMIN_IDS and not (home and quiz.same(msg.chat, home)):     # mukofoti bor: begona guruhda faqat bosh admin boshlaydi
        await msg.reply("🧠 Quizni faqat rasmiy guruhda boshlay olasiz.")
        return
    if not chat:
        await msg.reply("❗ Rasmiy guruh ulanmagan. /admin → 📢 Obuna, yoki buyruqni guruhning o'zida yozing.")
        return
    err = await quiz.start(msg.bot, chat, int(arg))
    if not err:
        quiz.RUN["act"] = await acts.did(msg.bot, msg.from_user.id, "quiz", f"{arg} savol", text=f"🧠 {arg} savollik quiz boshladi.")
    if err or here:
        await msg.reply(err or "✅ Quiz guruhda boshlandi.")


@router.callback_query(can_quiz, F.data == "adm_quiz")
async def cb_quiz(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    own, ts = await db.val("SELECT COUNT(*) FROM quiz_q"), await quiz.topics()
    on = [(t, len(qs)) for t, qs, x in ts.values() if x]
    me = cb.from_user.id            # mukofotni faqat bosh admin, savollarni yana «✍️ Savollar» vazifasidagi yordamchi o'zgartiradi
    boss, ask = me in ADMIN_IDS, staff.can(me, "ask")
    names = "hammasi" if len(on) == len(ts) else ", ".join(t for t, _ in on) or "❗ tanlanmagan"
    await show(cb, f"🧠 <b>Quiz</b>\n\nGuruhda <code>/quiz 10</code> deb yozing yoki pastdagi tugmani bosing.\n"
                   f"Har savolga {QUIZ_SEC} soniya.\n\n📚 Mavzular: <b>{names}</b> ({sum(n for _, n in on)} ta savol)\n\n"
                   f"🎁 <b>Mukofotlar</b>\n{quiz.prizes_text(await quiz.prizes())}",
               ([[("⏹ Quizni to'xtatish", "adm_quizgo:0")]] if quiz.RUN else
                [[(f"▶️ {n} ta", f"adm_quizgo:{n}") for n in (5, 10, 20, 30)]])
               + grid([("📚 Mavzular", "adm_quizt")] + ([("🎁 Mukofot", "adm_quizp"), ("📅 Rejalash", "adm_pl")] if boss else [])
                      + ([("➕ Savol", "adm_quizadd"), (f"✍️ Savollar ({own})", "adm_quizq")] if ask else []) + [("🛠 Admin panel", "adm")]))


@router.callback_query(can_quiz, F.data.startswith("adm_quizgo:"))
async def cb_quiz_go(cb: CallbackQuery, state: FSMContext):
    n = min(QUIZ_MAX, int(cb.data[11:]))
    if not n:
        if quiz.stop():
            await acts.did(cb.bot, cb.from_user.id, "stop")
        await alert(cb, "Quiz to'xtatildi.")
        return
    if not quiz.group_id():
        await alert(cb, "Rasmiy guruh ulanmagan: Admin panel → 📢 Obuna")
        return
    err = await quiz.start(cb.bot, quiz.group_id(), n)
    if not err:
        quiz.RUN["act"] = await acts.did(cb.bot, cb.from_user.id, "quiz", f"{n} savol", text=f"🧠 {n} savollik quiz boshladi.")
    await alert(cb, err or f"✅ {n} savollik quiz guruhda boshlandi!")
    await cb_quiz(cb, state)


# mavzuning tugmadagi qisqa nomi
TOPIC_BTN = {"game": "Botimiz", "anime": "Anime", "japan": "Yaponiya", "uz": "Yurtimiz", "world": "Geografiya", "sci": "Tabiat", "hist": "Tarix", "art": "Kitob",
             "sport": "Sport", "lang": "Tillar", "tech": "Texnika", "mind": "Mantiq", "own": "O'zimniki"}


@router.callback_query(can_quiz, F.data.regexp(r"^adm_quizt(:\w+)?$"))
async def cb_quiz_topics(cb: CallbackQuery):
    key, ts = cb.data.partition(":")[2], await quiz.topics()
    on = [k for k, (_, _, x) in ts.items() if x]
    if key == "all":
        on = list(ts)
    elif key == "none":
        on = []
    elif key in ts:
        on = [k for k in ts if (k in on) != (k == key)]
    if key:         # hammasi tanlangan bo'lsa, keyin qo'shiladigan mavzular ham kiradi
        was = await db.get_setting("quiz_topics")
        await db.set_setting("quiz_topics", "" if len(on) == len(ts) else json.dumps(on))
        await acts.topics_changed(cb.from_user.id, was, f"{len(on)}/{len(ts)} mavzu")
    btn = [(f"{'✅' if k in on else '▫️'} {TOPIC_BTN.get(k, t)}", f"adm_quizt:{k}") for k, (t, _, _) in ts.items()]
    await show(cb, f"📚 <b>Quiz mavzulari</b>\n\nTanlangan: {len(on)}/{len(ts)}, jami <b>{sum(len(ts[k][1]) for k in on)}</b> ta savol.\n"
                   "Savollar tanlangan mavzulardan teng aralashtirib olinadi. Tanlov keyingi quizlarga ham saqlanadi.\n\n"
                   "Savollar soni: " + ", ".join(f"{t} {len(qs)}" for t, qs, _ in ts.values()),
               grid(btn) + [[("✅ Hammasi", "adm_quizt:all"), ("▫️ Tozalash", "adm_quizt:none"), ("⬅️ Quiz", "adm_quiz")]])


async def prize_view():
    p = await quiz.prizes()
    rest = p[3] if len(p) > 3 else 0
    steps = [("🥇", 0, 100), ("🥈", 1, 100), ("🥉", 2, 50), ("🎖", 3, 10)]
    rows = [[(f"➖{n}", f"adm_quizp:{i}:-{n}"), (f"{m} {game.num(p[i] if i < 3 else rest)}", "noop"), (f"➕{n}", f"adm_quizp:{i}:{n}")] for m, i, n in steps]
    rows.append([("➖1", "adm_quizp:4:-1"), (f"🏁 {len(p)} o'rin", "noop"), ("➕1", "adm_quizp:4:1")])
    return (f"🎁 <b>Quiz mukofotlari</b>\n\n{quiz.prizes_text(p)}\n\n💰 Bitta quizga jami ko'pi bilan: <b>{game.money(sum(p))}</b>\n\n"
            "🎖 — 4-o'rindan keyingilarga, 🏁 — nechanchi o'ringacha berilishi. Ketayotgan quizga ta'sir qilmaydi.",
            rows + [[("✍️ Yozish", "adm_quizp:w"), ("♻️ Odatdagi", "adm_quizp:d"), ("⬅️ Quiz", "adm_quiz")]])


async def save_prizes(v):
    """v: 1-, 2-, 3-o'rin, keyingilarga, nechanchi o'ringacha"""
    *amount, last = v
    amount = [max(0, min(QUIZ_PRIZE_MAX, x)) for x in amount]
    last = max(QUIZ_PLACES[0], min(QUIZ_PLACES[1], last))
    await db.set_setting("quiz_prizes", json.dumps(amount[:3] + [amount[3]] * (last - 3)))


@router.callback_query(is_admin, F.data.regexp(r"^adm_quizp(:(w|d|[0-4]:-?\d{1,3}))?$"))
async def cb_quiz_prizes(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, act, step = (cb.data.split(":") + ["", ""])[:3]
    if act == "w":
        await state.set_state(Admin.quiz_prize)
        await show(cb, "✍️ 5 ta son yozing: 1-, 2-, 3-o'rin mukofoti, keyingilarga beriladigani va nechanchi o'ringacha.\n\nMasalan: <code>500 300 200 50 10</code>\n"
                       f"Mukofot ko'pi bilan {game.money(QUIZ_PRIZE_MAX)}, o'rin {QUIZ_PLACES[0]} dan {QUIZ_PLACES[1]} gacha.", [[("❌ Bekor qilish", "adm_quizp")]])
        return
    if act == "d":
        await db.set_setting("quiz_prizes", "")
    elif act:
        p = await quiz.prizes()
        v = p[:3] + [p[3] if len(p) > 3 else 0, len(p)]
        v[int(act)] += int(step)
        if act == "3" and len(p) == 3:          # 4-o'rin yopiq edi: summa qo'yilsa ochiladi
            v[4] = 4
        await save_prizes(v)
    await show(cb, *await prize_view())


@router.message(is_admin, Admin.quiz_prize, F.text, ~F.text.startswith("/"))
async def msg_quiz_prizes(msg: Message, state: FSMContext):
    v = msg.text.split()
    if len(v) != 5 or not all(x.isdecimal() and int(x) <= QUIZ_PRIZE_MAX for x in v) or not QUIZ_PLACES[0] <= int(v[4]) <= QUIZ_PLACES[1]:
        await msg.answer("❗ 5 ta son yozing. Masalan: <code>500 300 200 50 10</code>", reply_markup=kb([[("❌ Bekor qilish", "adm_quizp")]]))
        return
    await state.clear()
    await save_prizes([int(x) for x in v])
    text, rows = await prize_view()
    await msg.answer("✅ Saqlandi.\n\n" + text, reply_markup=kb(rows))


@router.callback_query(can_ask, F.data == "adm_quizadd")
async def cb_quiz_add(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.quiz)
    await show(cb, "➕ <b>Savol qo'shish</b>\n\n1-qatorda savol, keyingi qatorlarda javoblar. To'g'ri javob oldiga <code>+</code> qo'ying:\n\n"
                   "<code>To'damizning eng zo'r mototsikli qaysi?\n+ Kuchli mototsikl\nEski mototsikl\nVelosiped</code>\n\n"
                   "Bir nechta savolni bo'sh qator bilan ajratib, bittada yuborsa ham bo'ladi.", [[("✍️ Savollar", "adm_quizq"), ("🛠 Admin panel", "adm")]])


def parse_questions(text):
    """(savollar, xatolar)"""
    good, bad = [], []
    for block in text.replace("\r", "").split("\n\n"):
        rows = [r.strip() for r in block.split("\n") if r.strip()]
        if not rows:
            continue
        right = [r[1:].strip() for r in rows[1:] if r.startswith("+")]
        wrong = [r for r in rows[1:] if not r.startswith("+")]
        opts = right + wrong
        if len(right) != 1 or not right[0] or not 1 <= len(wrong) <= 9 or len(rows[0]) > 280 \
                or max(map(len, opts)) > 100 or len(set(opts)) != len(opts):
            bad.append(rows[0][:60])
        else:
            good.append([rows[0]] + opts)
    return good, bad


@router.message(can_ask, Admin.quiz, F.text, ~F.text.startswith("/"))
async def msg_quiz_add(msg: Message):
    good, bad = parse_questions(msg.text)
    ids = [await db.run("INSERT INTO quiz_q(data) VALUES(?)", json.dumps(q, ensure_ascii=False)) for q in good]
    if ids:
        await acts.log(msg.from_user.id, f"Quizga {len(ids)} ta savol qo'shildi: {good[0][0][:60]}", "ask", "+" + ",".join(map(str, ids)), f"+{len(ids)}: {good[0][0]}")
    text = f"✅ {len(good)} ta savol qo'shildi. Yana yuborishingiz mumkin." if good else ""
    if bad:
        text += ("\n\n" if text else "") + "❗ Qabul qilinmadi (bitta «+» to'g'ri va kamida bitta noto'g'ri javob kerak):\n• " \
                + "\n• ".join(esc(b) for b in bad[:10])
    await msg.answer(text or "❗ Savol topilmadi.", reply_markup=kb([[("✍️ Savollar", "adm_quizq"), ("🛠 Admin panel", "adm")]]))


async def questions(cb, page=0) -> None:
    """Qo'shilgan savollar: 10 tadan, javoblari bilan."""
    n = await db.val("SELECT COUNT(*) FROM quiz_q")
    page = max(0, min(page, (n - 1) // 10))
    rows = [(r["id"], json.loads(r["data"])) for r in await db.all("SELECT * FROM quiz_q ORDER BY id DESC LIMIT 10 OFFSET ?", page * 10)]
    text = "\n".join(f"{i}. {esc(q[0][:120])}\n    ✅ {esc(q[1][:60])}" for i, (_, q) in enumerate(rows, page * 10 + 1))
    await show(cb, f"✍️ <b>Qo'shilgan savollar: {n} ta</b>\n\n" + (f"{text}\n\n🗑 O'chirish uchun raqamini bosing." if rows else "Hali savol qo'shilmagan."),
               grid([(f"🗑 {i}", f"adm_quizdel:{qid}:{page}") for i, (qid, _) in enumerate(rows, page * 10 + 1)], 5)
               + [([("◀️", f"adm_quizq:{page - 1}")] if page else []) + ([("▶️", f"adm_quizq:{page + 1}")] if (page + 1) * 10 < n else []), [("➕ Savol qo'shish", "adm_quizadd")], [("🧠 Quiz", "adm_quiz"), ("🛠 Admin panel", "adm")]])


@router.callback_query(can_ask, F.data.regexp(r"^adm_quizq(:\d{1,4})?$"))
async def cb_quiz_list(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await questions(cb, int(cb.data[10:] or 0))


@router.callback_query(can_ask, F.data.regexp(r"^adm_quizdel:\d{1,9}(:\d{1,4})?$"))
async def cb_quiz_del(cb: CallbackQuery):
    qid, page = map(int, (cb.data.split(":") + ["0"])[1:3])
    old = await db.val("SELECT data FROM quiz_q WHERE id=?", qid)
    if old and await db.change("DELETE FROM quiz_q WHERE id=?", qid):
        q = json.loads(old)[0]
        await acts.log(cb.from_user.id, f"Quiz savoli o'chirildi: {q[:60]}", "ask", f"-{qid}", f"o'chirdi: {q}", info=old)
    await questions(cb, page)


# ------------------------------------------------------------------ kanal yangiliklari
_posts: dict[int, Message] = {}        # admin -> kanalga chiqarmoqchi bo'lgan xabari (xotirada)


@router.callback_query(can_news, F.data == "adm_news")
async def cb_news(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _posts.pop(cb.from_user.id, None)
    on, wait = await db.get_setting("news_on", "1") == "1", await db.val("SELECT COUNT(*) FROM news WHERE sent=0")
    ch = CHATS["channel"]
    await show(cb, f"📰 <b>Kanal yangiliklari</b> — {'✅ yoniq' if on else '''⏸ o'chiq'''}\nKanal: {esc(ch['title'] or ch['id'] or 'ulanmagan')}\n\n"
                   "Bot kanalga o'zi yozadi:\n• darhol: urush boshlandi/tugadi, 📜 urush solnomasi, yangi Don, bosqin e'loni va natijasi, mavsum, hafta g'oliblari, "
                   "x2 daromad, admin e'lonlari\n"
                   f"• jamlab: bozor va yangi to'dalar — har {NEWS_MIN // 60} soatda\n• faqat guruhda: oddiy janglar va 📖 bosqin hikoyasi\n\n"
                   f"🗞 Navbatda: {wait} ta voqea",
               [[("⏸ O'chirish" if on else "▶️ Yoqish", "adm_newssw"), ("🗞 Chiqarish", "adm_newsgo"), ("👁 Tekshirish", "adm_newstest")],
                [("✍️ Kanalga yozish", "adm_newsw"), ("🛠 Admin panel", "adm")]])


@router.callback_query(is_admin, F.data == "adm_newssw")
async def cb_news_switch(cb: CallbackQuery, state: FSMContext):
    on = await db.get_setting("news_on", "1") == "1"
    await db.set_setting("news_on", "0" if on else "1")
    await acts.log(cb.from_user.id, "Kanal yangiliklari " + ("o'chirildi" if on else "yoqildi"))
    await cb_news(cb, state)


@router.callback_query(can_news, F.data == "adm_newsgo")
async def cb_news_now(cb: CallbackQuery, state: FSMContext):
    if not await news.enabled():
        await alert(cb, "Kanal ulanmagan yoki yangiliklar o'chiq.")
        return
    sent = await news.digest(cb.bot)
    if sent:
        await acts.log(cb.from_user.id, "Yig'ilgan yangiliklar kanalga chiqarildi", "news", "", "yig'ilganlari")
    await alert(cb, "🗞 Kanalga yuborildi." if sent else "Hozircha yangi voqea yo'q.")
    await cb_news(cb, state)


@router.callback_query(is_admin, F.data == "adm_newstest")
async def cb_news_test(cb: CallbackQuery):
    if not CHATS["channel"]["id"]:
        await alert(cb, "Kanal ulanmagan: Admin panel → 📢 Obuna")
        return
    try:
        await cb.bot.send_message(CHATS["channel"]["id"], sign("📰 Tokio yangiliklari shu yerda chiqadi!"))
        await alert(cb, "✅ Kanalga yozildi. Hammasi joyida.")
    except Exception as e:
        await alert(cb, f"❌ Kanalga yoza olmadim. Botga kanalda «Xabar joylash» huquqini bering.\n{str(e)[:80]}")


@router.callback_query(can_news, F.data == "adm_newsw")
async def cb_news_write(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.news)
    await show(cb, "✍️ Kanalga chiqadigan xabarni yuboring: matn, rasm yoki video. Qanday yuborsangiz, shunday chiqadi, ostiga bot havolasi qo'shiladi.\n\nAvval sizga ko'rsataman, tasdiqlaganingizdan keyin chiqadi.", [[("❌ Bekor qilish", "adm_news")]])


async def to_channel(msg: Message, markup=None, quiet=None, ch=None):
    """Admin posti kanalga (ch — sinov uchun boshqa chatga) o'zi yuborganidek chiqadi, ostida bot havolasi bilan."""
    ch, media = ch or CHATS["channel"]["id"], msg.photo or msg.video or msg.animation or msg.document or msg.audio or msg.voice
    if msg.text and size(text := sign(msg.html_text)) <= 4096:
        await msg.bot.send_message(ch, text, link_preview_options=msg.link_preview_options, reply_markup=markup, disable_notification=quiet)
    elif media and size(text := sign(msg.html_text if msg.caption else "")) <= 1024:
        await msg.bot.copy_message(ch, msg.chat.id, msg.message_id, caption=text, parse_mode="HTML", reply_markup=markup, disable_notification=quiet)
    else:       # stiker, dumaloq video yoki juda uzun matn: havola tugmada
        await msg.bot.copy_message(ch, msg.chat.id, msg.message_id, disable_notification=quiet, reply_markup=markup or kb([[("🎮 O'yinga kirish", "https://t.me/" + BOT_LINK[1:])]]))


def preview(bot, uid):
    """Yordamchi chiqarmoqchi bo'lgan post: bosh admin ruxsat berishdan oldin ko'radi."""
    post = _posts.get(uid)

    async def deliver(owner, attempt):
        await attempt(lambda: to_channel(post, ch=owner))
    return deliver if post else None


@router.message(can_news, Admin.news, ~F.text.startswith("/"))
async def msg_news(msg: Message, state: FSMContext):
    """Post avval adminning o'ziga chiqadi, kanalga tugma bosilgandan keyin."""
    if not CHATS["channel"]["id"]:
        await state.clear()
        await msg.answer("❗ Kanal ulanmagan: Admin panel → 📢 Obuna", reply_markup=kb([[("📰 Yangiliklar", "adm_news"), ("🛠 Admin panel", "adm")]]))
        return
    try:
        await to_channel(msg, ch=msg.chat.id)
    except Exception as e:
        await msg.answer(f"❌ Telegram bu xabarni qabul qilmadi: {esc(str(e)[:200])}\nBoshqasini yuboring.", reply_markup=kb([[("❌ Bekor qilish", "adm_news")]]))
        return
    _posts[msg.from_user.id] = msg
    await msg.answer("👆 Kanalda shunday chiqadi.\n\nYoqmasa, yangisini yuboring: shunisi almashadi.", reply_markup=kb([[("📰 Kanalga chiqarish", "adm_newsok"), ("❌ Bekor qilish", "adm_news")]]))


@router.callback_query(can_news, F.data == "adm_newsok")
async def cb_news_ok(cb: CallbackQuery, state: FSMContext):
    me = cb.from_user.id
    post = _posts.pop(me, None)
    if await state.get_state() == Admin.news.state:
        await state.clear()
    if not post:
        await alert(cb, "Bu post chiqib bo'lgan yoki bekor qilingan.")
        return
    back = [[("📰 Yangiliklar", "adm_news"), ("🛠 Admin panel", "adm")]]
    try:
        await to_channel(post)
    except Exception as e:
        _posts[me] = post
        await show(cb, f"❌ Chiqmadi: {esc(str(e)[:200])}\nBotga kanalda «Xabar joylash» huquqini bering.", [[("🔄 Qayta urinish", "adm_newsok")], *back])
        return
    what = (post.text or post.caption or "media")[:80]
    await acts.log(me, f"Kanalga post chiqardi: {what}", "news", "", what)
    await show(cb, "✅ Kanalga chiqdi.", back)
