"""python sec.py [output.jsonl | result.json] [analysis_output.json]"""
import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import median, mean

ME_NAME = "daniel pakulove"
GIRL_NAME = None
PAUSE = 6 * 3600
STOP = set("""
без безо близ в во вместо вне внутри внутрь возле вокруг вопреки вслед вследствие вдоль ввиду
для до за из изо из-за из-под изнутри к ко кроме между меж мимо на над надо напротив
насчет о об обо от ото перед передо пред по под подо после при про против ради с со
сквозь среди у через чрез спустя благодаря относительно согласно подобно навстречу
вопреки около поверх путем помимо позади посреди поперек вплоть вблизи внизу
впереди вдали насупротив вдогонку накануне наравне сзади свыше сверх включая исключая
несмотря невзирая касательно посредством ввиду наподобие вроде вдобавок вместо
течение продолжение связи счет поводу время силу отношении
и а но или да нет что чтобы как так это тот то если когда где кто я ты он она мы вы они
мне тебе меня тебя ему ей нам вам их его ее нас вас им мой твой себя свой все вот уже
бы был была было были есть не ни же ли ну еще просто тут там очень только потому тоже
быть вот сейчас тогда давай почему можно вообще даж даже уж ага угу ок блин ладно
a an the to of and or in on at for from by with about into over under through without
as is are you i it that this but between before after near against around during out off
""".split())
WORD = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
LINK = re.compile(r"(?:https?://|www\.)\S+|@\w+", re.I)
BASE = r"[\U0001f300-\U0001faff\u2600-\u27bf]\ufe0f?[🏻-🏿]?"
EMOJI = re.compile(r"[🇦-🇿]{2}|[0-9#*]\ufe0f?\u20e3|" + BASE + "(?:\u200d" + BASE + ")*")


def read_messages(path):
    raw = Path(path).read_text(encoding="utf-8-sig").strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = (json.loads(line) for line in raw.splitlines() if line.strip())
    else:
        if isinstance(data, dict):
            data = data.get("messages", [data])
    rows = []
    for m in data:
        if not m.get("from") or m.get("type", "message") != "message":
            continue
        t = datetime.fromisoformat(m["date"].replace("Z", "+00:00"))
        if t.tzinfo:
            t = t.astimezone(timezone.utc).replace(tzinfo=None)
        s = m.get("text") or ""
        if isinstance(s, list):
            s = "".join(p if isinstance(p, str) else p.get("text", "") for p in s)
        rows.append((t, m["from"], s.strip(), m.get("reply_to_message_id") is not None))
    return sorted(rows, key=lambda row: row[0])


def divide(a, b, scale=1):
    return round(scale * a / b, 4) if b else None


def profile(rows, runs, delays, starts):
    n = len(rows)
    words, top, pairs, emojis, flags = (Counter() for _ in range(5))
    lengths = []
    for t, _, text, reply in rows:
        clean = LINK.sub(" ", text)
        tokens = WORD.findall(clean.casefold().replace("ё", "е").replace("‑", "-").replace("–", "-"))
        words.update(tokens)
        top.update(w for w in tokens if len(w) > 1 and w not in STOP)
        pairs.update(a+" "+b for a,b in zip(tokens, tokens[1:]) if a not in STOP and b not in STOP)
        icons = EMOJI.findall(text)
        emojis.update(icons)
        if tokens:
            lengths.append(len(tokens))
        flags.update(dict(chars=len(text), question="?" in clean, shout="!" in clean,
                          emoji=bool(icons), reply=reply, empty=not text, night=t.hour < 6,
                          caps=clean.isupper() and sum(c.isalpha() for c in clean)>=3,
                          laugh=bool(re.search(r"(?:ха){2,}|(?:ах){2,}|\bлол\b|(?:ha){2,}|😂|🤣", clean, re.I)),
                          dots="..." in clean or "…" in clean, link=bool(LINK.search(text)),
                          brackets=bool(re.search(r"\)+\s*$", text))))
    size = sum(words.values())
    days = len({r[0].date() for r in rows})
    hours = Counter(r[0].hour for r in rows)
    week = Counter(r[0].weekday() for r in rows)
    return dict(
        messages=n, days=days, daily=divide(n, days), words=size, chars=flags['chars'],
        length=divide(size,len(lengths)), typical=median(lengths) if lengths else None,
        short=divide(lengths.count(1),len(lengths),100),
        long=divide(sum(x>=20 for x in lengths),len(lengths),100),
        unique=len(words), once=divide(sum(v==1 for v in words.values()),len(words),100),
        letters=divide(sum(sum(c.isalpha() for c in w)*c for w,c in words.items()),size),
        starts=starts, runs=len(runs), chain=mean(runs), multi=divide(sum(x>=3 for x in runs),len(runs),100),
        replies=len(delays), speed=median(delays) if delays else None,
        average=mean(delays) if delays else None,
        quick=divide(sum(x<=60 for x in delays),len(delays),100),
        icons=sum(emojis.values()), hours=[hours[i] for i in range(24)], week=[week[i] for i in range(7)],
        top=top, pairs=pairs, emojis=emojis,
        **{k:divide(flags[k],n,100) for k in "question shout emoji reply empty night caps laugh dots link brackets".split()})


def analyze_dialogue(input_path, output_path):
    rows = read_messages(input_path)
    names = list(dict.fromkeys(r[1] for r in rows))
    if ME_NAME in names:
        names.insert(0, names.pop(names.index(ME_NAME)))
    if GIRL_NAME and GIRL_NAME in names and names[0] != GIRL_NAME:
        names = [names[0], GIRL_NAME]
    if len(names) != 2:
        raise ValueError("Нужны два участника. Для группы задайте ME_NAME и GIRL_NAME.")
    rows = [r for r in rows if r[1] in names]
    runs, delays, starts = [[], []], [[], []], [0, 0]
    prev = None
    for t, name, *_ in rows:
        i = names.index(name)
        gap = (t-last).total_seconds() if prev is not None else None
        new = gap is None or gap >= PAUSE
        if new:
            starts[i] += 1
        elif i != prev:
            delays[i].append(gap)
        if new or i != prev:
            runs[i].append(1)
        else:
            runs[i][-1] += 1
        prev, last = i, t
    people = [profile([r for r in rows if r[1]==name],runs[i],delays[i],starts[i])
              for i,name in enumerate(names)]
    ranks = {}
    for key in ("top","pairs","emojis"):
        a,b = [p.pop(key) for p in people]
        keys = set(w for counter in (a,b,a+b) for w,_ in counter.most_common(20))
        ranks[key] = [[w,a[w],b[w]] for w in sorted(keys)]
    result = dict(names=names, people=people, ranks=ranks, pause=PAUSE/3600,
                  dates=[rows[i][0].strftime("%d.%m.%Y") for i in (0,-1)])
    Path(output_path).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", default="output.jsonl")
    parser.add_argument("target", nargs="?", default="analysis_output.json")
    args = parser.parse_args()
    analyze_dialogue(args.source,args.target)
