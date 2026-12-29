"""YouTube ভিডিওর লিংক থেকে কমেন্টের id আর লেখা আনে। কমেন্টকারীর কোনো তথ্য নেয় না, কিছু সেভও করে না।
ব্যবহার:  from youtube import fetch_comments;  fetch_comments("https://youtu.be/...")
"""
import json
import os
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API = "https://www.googleapis.com/youtube/v3/commentThreads"
VIDEO_ID = re.compile(r"(?:youtube\.com/(?:watch\?(?:\S*&)?v=|shorts/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])")
# 0, 880 বা + দিয়ে শুরু ৯-১৪ অঙ্কের নম্বর, মাঝে ফাঁকা বা - থাকলেও। \d বাংলা অঙ্কও ধরে।
PHONE = re.compile(r"(?<!\d)(?:\+ ?\d|[8৮][8৮][0০]|[0০]\d)(?:[ ().-]{0,3}\d){7,12}(?!\d)")


class YoutubeError(Exception):
    """স্ক্রিনে দেখানোর মতো বাংলা বার্তা। এতে কখনো key থাকে না।"""


def error_message(status, body):
    """Google-এর error থেকে সোজা বাংলা কথা।"""
    try:
        error = json.loads(body)["error"]
        reasons = " ".join(e.get("reason", "") for e in [*error.get("errors", []), *error.get("details", [])])
    except (ValueError, KeyError, TypeError, AttributeError):
        reasons = ""
    if "commentsDisabled" in reasons:
        return "এই ভিডিওতে কমেন্ট বন্ধ"
    if status == 429 or re.search("quota|LimitExceeded", reasons, re.IGNORECASE):
        return "আজকের সীমা শেষ"
    if status == 401 or re.search("API_KEY|keyInvalid|SERVICE_DISABLED|accessNotConfigured", reasons):
        return "key কাজ করছে না"
    if status == 404 or "forbidden" in reasons:          # forbidden = private ভিডিও
        return "ভিডিও পাওয়া যায়নি"
    return "YouTube ঠিকমতো উত্তর দেয়নি"


def fetch_comments(url):
    match = VIDEO_ID.search(url)
    if not match:
        raise YoutubeError("লিংক ঠিক নেই")
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()   # Vercel-এর Environment Variables থেকে
    if not re.fullmatch(r"[\x21-\x7e]+", key):           # ফাঁকা বা ভাঙা key পাঠালে error-এ key ছাপা হতে পারে
        raise YoutubeError("key কাজ করছে না")

    query = urlencode({"part": "snippet", "videoId": match.group(1), "maxResults": 20,
                       "order": "relevance", "textFormat": "plainText"})
    try:
        # key শুধু header-এ যায়, URL-এ নয়
        with urlopen(Request(f"{API}?{query}", headers={"X-goog-api-key": key}), timeout=8) as response:
            items = json.load(response)["items"]
    except HTTPError as e:
        raise YoutubeError(error_message(e.code, e.read())) from None
    except OSError:
        raise YoutubeError("ইন্টারনেট নেই") from None
    if not items:
        raise YoutubeError("কোনো কমেন্ট নেই")
    comments = [item["snippet"]["topLevelComment"] for item in items]
    return [{"id": c["id"], "text": PHONE.sub("[ফোন নম্বর]", c["snippet"]["textDisplay"])} for c in comments]
