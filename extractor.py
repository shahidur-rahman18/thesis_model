"""একটি পোস্ট থেকে জায়গা, প্রয়োজন, জরুরি মাত্রা আর "যাচাই দরকার" চিহ্ন বের করে।
ব্যবহার:  from extractor import extract;  extract("মিরপুরে মা চাপা পড়ে আছেন")
"""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path


def clean(text):
    """একই অক্ষরের আলাদা রূপ এক করে, ছোট হাতের করে, বাড়তি ফাঁকা সরায়।"""
    text = unicodedata.normalize("NFC", str(text)).lower()
    return re.sub(r"\s+", " ", re.sub("[\u200b-\u200d\ufeff]", "", text)).strip()


def pattern(words):
    """শব্দের শুরু মিলিয়ে খোঁজে: 'উদ্ধার' দিলে 'উদ্ধারের'-ও ধরে, কিন্তু 'আটকা' দিলে 'আটকে' ধরে না।"""
    return re.compile(r"(?<![\w\u0980-\u09ff])(?:" + "|".join(clean(w) for w in words) + ")")


# ---------- ১. শব্দের তালিকা (নতুন শব্দ লাগলে শুধু এখানে যোগ করতে হবে) ----------
TRAPPED = ["আটকা", "আটকে", "চাপা প", "ধ্বংসস্তূপ", "ধ্বংসস্তুপ", "পানিবন্দি", "পানিবন্দী", "পানি বন্দি",
           "trapped", "stuck", "buried", "under the rubble", "under rubble", "atka", "atke", "chapa por"]
BLEEDING = ["রক্তক্ষরণ", "রক্ত পড়", "রক্ত ঝর", "রক্ত বের", "রক্তাক্ত", "bleeding"]
VULNERABLE = ["শিশু", "বাচ্চা", "নবজাতক", "বৃদ্ধ", "বয়স্ক", "গর্ভবতী", "প্রসূতি",
              r"child(?:ren)?\b", r"bab(?:y|ies)\b", "infant", "elderly", "pregnant", "baccha"]
INJURED = ["আহত", "জখম", "হাত ভেঙ", "পা ভেঙ", "injured", "wounded", "ahoto"]

NEEDS = {
    "উদ্ধার": ["উদ্ধার", "বাঁচান", "বাচান", "বাঁচাও", "বাচাও", "নৌকা", "স্পিডবোট", "স্পিড বোট", "স্পীডবোট", "স্পীড বোট", "বোট",
               r"rescue\b", "save us", "save me", r"boats?\b", "bachan", "bachao", "uddhar"] + TRAPPED,
    "চিকিৎসা": ["অ্যাম্বুলেন্স", "এম্বুলেন্স", "এ্যাম্বুলেন্স", "ওষুধ", "ঔষধ", "ডাক্তার(?! বা)", "চিকিৎসা", "হাসপাতালে নেওয়া", "রক্ত লাগ", "রক্ত দরকার", "স্যালাইন",
                "ambulance", "medicine", "medical", "doctor", "need blood", "oshudh"] + BLEEDING + INJURED,
    "খাবার": ["খাবার(?! পানি)", "খাদ্য", "না খেয়ে", "খেতে পার", "খেতে পাচ্ছে না", "ক্ষুধা", "ক্ষুধার্ত", "শুকনো খাবার", r"foods?\b", "hungry", "khabar"],
    "পানি": ["খাবার পানি", "খাওয়ার পানি", "বিশুদ্ধ পানি", "পানি নেই", "পানি নাই", "পানি দরকার", "পানি লাগ", "পানির অভাব",
             "drinking water", "clean water", "need water", "no water"],
    "আশ্রয়": ["আশ্রয়", "তাঁবু", "থাকার জায়গা", "কম্বল", "shelter", r"tents?\b", "blanket", "homeless"],
}

HEARSAY = ["শুনলাম", "শুনেছি", "শুনছি", "শোনা যাচ্ছে", "শোনা গেছে", "নাকি", "কে যেন", "গুজব",
           "i heard", "heard that", "reportedly", "apparently", "rumou?r", "shunlam"]
SHARE = ["শেয়ার কর", "শেয়ার দিন", "শেয়ার দেন", "ভাইরাল কর", "ছড়িয়ে দিন", "ছড়িয়ে দেন",
         r"please share\b", r"pls share\b", "share this", "share kor", "make this viral"]
HUGE = ["হাজার হাজার", "হাজারো", "লাখ লাখ", "লক্ষ লক্ষ", "লাখো", "পুরো শহর", "সব শেষ",
        "thousands", "millions", "entire city", "whole city"]

TRAPPED_RE, BLEEDING_RE, VULNERABLE_RE, INJURED_RE = map(pattern, (TRAPPED, BLEEDING, VULNERABLE, INJURED))
NEEDS_RE = {name: pattern(words) for name, words in NEEDS.items()}
FLAGS_RE = {"শোনা কথা": pattern(HEARSAY), "ছড়ানোর চাপ": pattern(SHARE), "অস্বাভাবিক বড় দাবি": pattern(HUGE)}

# ---------- ২. জায়গার তালিকা ----------
# ঢাকার এলাকা, সেক্টর আর ব্লকের অবস্থান OpenStreetMap থেকে নেওয়া ("osm" ঘর থাকা সারিগুলো, ODbL)।
# "needs_dhaka": নামটা অন্য জেলাতেও থাকতে পারে, তাই লেখায় ঢাকার উল্লেখ থাকলে তবেই ধরি
ALL_PLACES = json.loads((Path(__file__).parent / "places.json").read_text(encoding="utf-8"))
SUFFIX = clean("(?:ের|েও|ে|র|রে|তে|তেও|য়|এর|এ|কে|বাসীর|বাসী|বাসি)?")
# এই উপজেলাগুলোর নাম সাধারণ শব্দ বা মানুষের নামও, তাই পাশে "উপজেলা/থানা" থাকলে তবেই জায়গা ধরি
COMMON_WORD = {"বিরল", "তালা", "পলাশ", "মদন", "লামা", "রুমা", "বাঘা", "নকলা"}
LEVEL = {"area": 0, "upazila": 1, "district": 2}          # ছোট জায়গা আগে
DHAKA = clean("ঢাকা")
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
SECTORS, NUMBERED, BLOCKS, PLACES = {}, {}, {}, []        # ("উত্তরা", 7), ("মিরপুর", 10), ("লালমাটিয়া", "C")
for p in ALL_PLACES:
    numbered = re.fullmatch(r"(.+) ([০-৯]+)", p["name"])
    if "sector" in p:
        SECTORS[p["area"], p["sector"]] = p
    elif "block" in p:
        BLOCKS[p["area"], p["block"]] = p
    elif p["level"] == "area" and numbered:
        NUMBERED[numbered[1], int(numbered[2].translate(BN_DIGITS))] = p
    else:
        PLACES.append(p)


def loose(name):
    """এলাকার নামে ফাঁকা/হাইফেন আর ি-ী, ু-ূ, ন-ণ এর তফাত মানি না: 'নয়াপল্টন' = 'নয়া পল্টন'।"""
    rx = re.sub(r"(?:\\[ -])+", r"[\\s-]*", re.escape(clean(name)))
    return re.sub("[িী]", "[িী]", re.sub("[ুূ]", "[ুূ]", re.sub("[নণ]", "[নণ]", rx)))


NAME_COUNT = Counter(p["name"] for p in PLACES if p["level"] == "upazila")
for p in PLACES:
    names = "|".join((loose(n) if "osm" in p else re.escape(clean(n))) for n in [p["name"], *p["alt"]])
    after = " " + clean("(?:উপজেলা|থানা|upazila)") if p["name"] in COMMON_WORD else SUFFIX + r"(?![\w\u0980-\u09ff])"
    p["re"] = re.compile(r"(?<![\w\u0980-\u09ff])(?:" + names + ")" + after)

# তালিকায় নেই এমন জায়গা: "রহিমপুর গ্রাম", "বাবুনগর ইউনিয়ন"
NOT_NAME = {clean(w) for w in "এই সেই ঐ ওই আমার আমাদের তাদের কোন কোনো সব প্রতিটি প্রতি বিভিন্ন একটি একটা কয়েকটি অনেক নিজ পুরো ও এবং যে গ্রামের গ্রাম".split()}
UNLISTED_RE = re.compile(clean(r"([\u0980-\u09ff]+) (গ্রাম|ইউনিয়ন|উপজেলা|থানা|জেলা|রোড)"))


# ঠিকানার ছোট অংশ: "10 নম্বর রোড", "সেক্টর ৭", "ব্লক সি", "C block" (সংখ্যা আগে ইংরেজি করে নেওয়া হয়)
NO = clean(r"(?:নম্বর|নাম্বার|নং|no\.?|number|#)")
ROAD_WORD = clean(r"(?:রোড|সড়ক|লেন|লাইন|এভিনিউ|road|lane|avenue)")
SECTOR_WORD = clean(r"(?:সেক্টর|sector)")
SECTION_WORD = clean(r"(?:সেকশন|section)")
# "মিরপুর 10 জন আটকা", "মিরপুর 6 তলা ভবন", "মিরপুর 10 নম্বর রোড": এই সংখ্যাগুলো এলাকার নম্বর নয়
NOT_AREA_NO = (r"(?!\d|[.,:/]\d|\s*(?:-\s*\d+)?\s*(?:"
               + clean("জন|টি|টা|তলা|ঘ[ণন]্টা|মিনিট|দিন|বছর|হাজার|লাখ|লক্ষ|শত|মানুষ|পরিবার|শিশু|বাচ্চা|মাস|সপ্তাহ|কিমি|কিলো|মিটার|ফুট|গজ|টাকা|কেজি")
               + r"|people|person|peoples|child|kids|hours?|days?|minutes?|met(?:er|re)s?|km|feet|stor(?:ey|ied)|floors?|am\b|pm\b|th\b)"
               + rf"|\s*{NO}?\s*(?:{ROAD_WORD}(?!\W*{NO}?\W*\d)|{SECTOR_WORD}|" + clean("ওয়ার্ড|বাসা|বাড়ি|ward|house") + "))")
LETTERS = {clean(bn): en for bn, en in zip("এ বি সি ডি ই এফ জি এইচ আই জে কে এল এম এন পি".split(), "ABCDEFGHIJKLMNP")}
LETTER = "(" + "|".join(sorted(LETTERS, key=len, reverse=True)) + r"|[a-p])(?![\w\u0980-\u09ff])"
BLOCK_WORD = clean("(?:ব্লক|block)")
# শেষ অংশ: "they block a road" এর "a" ব্লকের নাম নয়, কিন্তু "block a road 5" এর "a" ব্লকের নাম
BLOCK_AFTER = re.compile(rf"{BLOCK_WORD}[\s:#-]*{LETTER}(?!(?<=k a)\s+(?!(?:{ROAD_WORD}|{SECTION_WORD}|{SECTOR_WORD}|house)\W*\d)[a-z]{{3,}})")
BLOCK_BEFORE = re.compile(rf"(?<![\w\u0980-\u09ff]){LETTER}[\s-]*{BLOCK_WORD}")


def number_near(text, word):
    """'7 নম্বর সেক্টর', 'সেক্টর 7', '7 সেক্টর': শব্দটার সাথের সংখ্যা।"""
    other = rf"(?<!\d )(?<!{clean('নম্বর')} )(?<!{clean('নং')} )(?:{ROAD_WORD}|{SECTOR_WORD}|{SECTION_WORD})\W*{NO}?\W*$"
    next_noun = rf"\s*{NO}\s*(?:{ROAD_WORD}|{SECTOR_WORD}|{BLOCK_WORD}|" + clean("বাসা|বাড়ি|ওয়ার্ড|house") + ")"   # "রোড, 5 নম্বর বাসা": 5 বাসার
    for rx in (rf"(?<!\d)(\d{{1,3}})\s*{NO}\s*{word}", rf"{word}\W{{0,3}}{NO}?\W{{0,3}}(\d{{1,3}})(?!\d|{next_noun})", rf"(?<!\d)(\d{{1,3}})\W?{word}"):
        for m in re.finditer(rx, text):
            # "রোড 5 সেক্টর 7": 5 রোডের, সেক্টরের নয়
            if rx.startswith("(?<") and re.search(other, text[:m.start(1)]):
                continue
            return int(m[1])
    return None


def block_near(text):
    after, before = BLOCK_AFTER.search(text), BLOCK_BEFORE.search(text)
    # "সি ব্লক এ আগুন": শেষের "এ" বিভক্তি; আর "মিরপুর 10 এ ব্লক সি": আগের "এ" বিভক্তি
    m = before if before and (not after or LETTERS.get(after[1]) == "A") else after
    return LETTERS.get(m[1], m[1].upper()) if m else None


def refine(area, text):
    """এলাকা পাওয়ার পর লেখায় সেকশন, সেক্টর, ব্লক, রোড থাকলে তালিকায় যতটুকু আছে ততটুকু ভেতরে যাই।
    যা তালিকায় নেই তা "approx"-এ থাকে, যাতে তথ্য না হারায় আর ভুল বিন্দুও না বসে।"""
    text = text.translate(BN_DIGITS)
    best, base, approx = area, area["name"], []
    if any(b == base for b, _ in NUMBERED):
        m = area["re"].search(text)
        near = re.compile(rf"\W{{0,3}}(?:{SECTION_WORD}\W{{0,3}})?{NO}?\W{{0,2}}(\d{{1,2}})" + NOT_AREA_NO).match(text, m.end())
        # "মিরপুরে 10 ..." এ সংখ্যাটা অন্য কিছুর হতে পারে, তাই "নম্বর/সেকশন" থাকলে তবেই
        inflected = re.search(clean("(?:ে|য়|তে|ের|র)$"), m[0]) and not m[0].endswith(clean(base))
        if near and inflected and not re.search(rf"{NO}|{SECTION_WORD}|{BLOCK_WORD}", text[m.end():near.end() + 8]):
            near = None
        number = int(near[1]) if near else number_near(text, SECTION_WORD)
        best = NUMBERED.get((base, number), best)
    if any(b == base for b, _ in SECTORS):
        number = number_near(text, SECTOR_WORD)
        if (base, number) in SECTORS:
            best = SECTORS[base, number]
        elif number:
            approx.append(f"সেক্টর {number}")
    block = block_near(text)
    if block and (best["name"], block) in BLOCKS:
        best = BLOCKS[best["name"], block]
    elif block:
        approx.append("ব্লক " + next(bn for bn, en in LETTERS.items() if en == block) if block in LETTERS.values() else f"ব্লক {block}")
    road = number_near(text, ROAD_WORD)
    if road:
        approx.append(f"রোড {road}")
    return best, ", ".join(approx).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))


def result(p, name, approx=""):
    return {"name": name, "lat": p["lat"], "lon": p["lon"], "level": p["level"], **({"approx": approx} if approx else {})}


def far(a, b):
    """দুই জায়গা মোটামুটি ৫ কিমির বেশি দূরে কি না।"""
    return abs(a["lat"] - b["lat"]) > 0.045 or abs(a["lon"] - b["lon"]) > 0.049


def pick_area(areas, spans):
    """কয়েকটা এলাকার নাম থাকলে লেখায় যেটা আগে; তবে "পল্লবী, মিরপুর" এ পাশাপাশি কাছের ছোটটা (পল্লবী) নিই।"""
    # "উত্তর বাড্ডা" পেলে তার ভেতরের "বাড্ডা" বাদ
    areas = [p for p in areas if not any(q is not p and spans[q["name"]][0] <= spans[p["name"]][0] and spans[p["name"]][1] <= spans[q["name"]][1]
                                         and spans[q["name"]] != spans[p["name"]] for q in areas)]
    areas.sort(key=lambda p: spans[p["name"]][0])
    first = areas[0]
    if len(areas) > 1 and "osm" not in first and "osm" in areas[1]:      # "osm" ছাড়া এলাকাগুলো বড় (মিরপুর, উত্তরা...)
        gap = spans[areas[1]["name"]][0] - spans[first["name"]][1]
        if gap <= 3 and not far(first, areas[1]):
            return areas[1]
    return first


def find_place(text):
    found = {id(p): m for p in PLACES if (m := p["re"].search(text))}
    hits = [p for p in PLACES if id(p) in found]
    if not any(p["level"] != "upazila" and clean(p["district"]) == DHAKA and not p.get("needs_dhaka") for p in hits):
        hits = [p for p in hits if not p.get("needs_dhaka")]
    # ভোলা জেলা আর "ভোলা যায় না" এক নয়
    if re.search(clean("ভোলা (যায়|যাবে|সম্ভব)"), text):
        hits = [p for p in hits if p["name"] != "ভোলা"]
    if not hits:
        m = UNLISTED_RE.search(text)
        if m and m.group(1) not in NOT_NAME:
            return {"name": f"{m.group(1)} {m.group(2)}", "lat": None, "lon": None}
        return None
    districts = {p["name"] for p in hits if p["level"] == "district"}

    def in_named_district(p):
        # তালিকার সব এলাকাই ঢাকা বা তার লাগোয়া (পূর্বাচল নারায়ণগঞ্জে, তবু লোকে "ঢাকার পূর্বাচল" লেখে)
        return p["district"] in districts or (p["level"] == "area" and "ঢাকা" in districts)

    # জেলার নামও লেখা থাকলে সেই জেলার জায়গাটাই ঠিক (কুষ্টিয়ার মিরপুর বনাম ঢাকার মিরপুর)
    hits.sort(key=lambda p: (not in_named_district(p), LEVEL[p["level"]]))
    best = hits[0]
    if best["level"] == "district":
        return result(best, best["name"])
    if best["level"] == "upazila":
        if NAME_COUNT[best["name"]] > 1 and best["district"] not in districts:
            return {"name": best["name"], "lat": None, "lon": None}   # একই নামে কয়েকটা উপজেলা, তাই ম্যাপে আন্দাজে বসাই না
        return result(best, f'{best["name"]}, {best["district"]}')
    areas = [p for p in hits if p["level"] == "area" and in_named_district(p) == in_named_district(best)]
    area = pick_area(areas, {p["name"]: found[id(p)].span() for p in areas})
    best, approx = refine(area, text)
    return result(best, f'{best["name"]}, {best["district"]}', approx)


# ---------- ৩. মূল কাজ ----------
def extract(text):
    t = clean(text)
    place = find_place(t)
    needs = [name for name, rx in NEEDS_RE.items() if rx.search(t)]

    if TRAPPED_RE.search(t) or BLEEDING_RE.search(t) or (VULNERABLE_RE.search(t) and needs):
        urgency = "High"
    elif "চিকিৎসা" in needs or "উদ্ধার" in needs:
        urgency = "Medium"
    else:
        urgency = "Low"

    reasons = [] if place else ["জায়গার নাম নেই"]
    reasons += [name for name, rx in FLAGS_RE.items() if rx.search(t)]
    return {"place": place, "needs": needs, "urgency": urgency, "verify": bool(reasons), "reasons": reasons}


if __name__ == "__main__":
    for post in ["মিরপুর ১০-এ আমার মা চাপা পড়ে আছেন, রক্ত পড়ছে, অ্যাম্বুলেন্স লাগবে",
                 "শুনলাম অনেকে আটকা, সবাই শেয়ার করুন"]:
        print(post, "\n  ", extract(post))
