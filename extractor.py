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
PLACES = json.loads((Path(__file__).parent / "places.json").read_text(encoding="utf-8"))
SUFFIX = clean("(?:ের|েও|ে|র|রে|তে|তেও|য়|এর|এ|কে|বাসীর|বাসী|বাসি)?")
# এই উপজেলাগুলোর নাম সাধারণ শব্দ বা মানুষের নামও, তাই পাশে "উপজেলা/থানা" থাকলে তবেই জায়গা ধরি
COMMON_WORD = {"বিরল", "তালা", "পলাশ", "মদন", "লামা", "রুমা", "বাঘা", "নকলা"}
LEVEL = {"area": 0, "upazila": 1, "district": 2}          # ছোট জায়গা আগে
NAME_COUNT = Counter(p["name"] for p in PLACES if p["level"] == "upazila")
for p in PLACES:
    names = "|".join(re.escape(clean(n)) for n in [p["name"], *p["alt"]])
    after = " " + clean("(?:উপজেলা|থানা|upazila)") if p["name"] in COMMON_WORD else SUFFIX + r"(?![\w\u0980-\u09ff])"
    p["re"] = re.compile(r"(?<![\w\u0980-\u09ff])(?:" + names + ")" + after)

# তালিকায় নেই এমন জায়গা: "রহিমপুর গ্রাম", "বাবুনগর ইউনিয়ন"
NOT_NAME = {clean(w) for w in "এই সেই ঐ ওই আমার আমাদের তাদের কোন কোনো সব প্রতিটি প্রতি বিভিন্ন একটি একটা কয়েকটি অনেক নিজ পুরো ও এবং যে গ্রামের গ্রাম".split()}
UNLISTED_RE = re.compile(clean(r"([\u0980-\u09ff]+) (গ্রাম|ইউনিয়ন|উপজেলা|থানা|জেলা|রোড)"))


def find_place(text):
    hits = [p for p in PLACES if p["re"].search(text)]
    # ভোলা জেলা আর "ভোলা যায় না" এক নয়
    if re.search(clean("ভোলা (যায়|যাবে|সম্ভব)"), text):
        hits = [p for p in hits if p["name"] != "ভোলা"]
    if not hits:
        m = UNLISTED_RE.search(text)
        if m and m.group(1) not in NOT_NAME:
            return {"name": f"{m.group(1)} {m.group(2)}", "lat": None, "lon": None}
        return None
    districts = {p["name"] for p in hits if p["level"] == "district"}
    # জেলার নামও লেখা থাকলে সেই জেলার জায়গাটাই ঠিক (কুষ্টিয়ার মিরপুর বনাম ঢাকার মিরপুর)
    hits.sort(key=lambda p: (p["district"] not in districts, LEVEL[p["level"]]))
    best = hits[0]
    if best["level"] == "district":
        return {"name": best["name"], "lat": best["lat"], "lon": best["lon"]}
    if best["level"] == "upazila" and NAME_COUNT[best["name"]] > 1 and best["district"] not in districts:
        return {"name": best["name"], "lat": None, "lon": None}   # একই নামে কয়েকটা উপজেলা, তাই ম্যাপে আন্দাজে বসাই না
    return {"name": f'{best["name"]}, {best["district"]}', "lat": best["lat"], "lon": best["lon"]}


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
