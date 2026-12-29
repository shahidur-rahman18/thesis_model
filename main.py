"""ড্যাশবোর্ডের জন্য API: পোস্ট নেয়, মডেল আর extractor-এর ফল একসঙ্গে ফেরত দেয়।
Vercel নিজেই main.py-র app চালায়। পিসিতে:  python -m uvicorn main:app --port 8000
"""
import json
import os
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, StringConstraints

from classifier import classify
from extractor import extract
from youtube import YoutubeError, fetch_comments

DEMO = json.loads((Path(__file__).parent / "demo_posts.json").read_text(encoding="utf-8"))
NO_PLACE = "জায়গার নাম নেই"
MAYBE_RESCUE = "ডাক হতে পারে"

app = FastAPI(title="Earthquake Rescue API")
# যেসব ঠিকানার স্ক্রিন এই API-কে ডাকতে পারে। Vercel-এর সেটিংসে ALLOWED_ORIGINS=https://আমার-সাইট.vercel.app (একাধিক হলে কমা দিয়ে)
ORIGINS = [o.strip().rstrip("/") for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", *ORIGINS], allow_methods=["*"], allow_headers=["*"])


class Post(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)]


def verify_reasons(label, info):
    """কোন কোন কারণে "যাচাই দরকার" দেখাব। মডেলের label কখনো বদলাই না।"""
    if label == "rescue":
        return info["reasons"]
    # শুধু জায়গার নাম নেই, এটা খবর বা মন্তব্যে স্বাভাবিক, তাই একা থাকলে দেখাই না
    reasons = [] if info["reasons"] == [NO_PLACE] else info["reasons"]
    # মডেল ডাক বলেনি, কিন্তু লেখায় আটকা/চাপা/রক্তক্ষরণের মতো বিপদের শব্দ আছে
    if info["urgency"] == "High":
        reasons = [MAYBE_RESCUE, *reasons]
    return reasons


@app.post("/analyze")
def analyze(post: Post):
    result = classify(post.text)
    info = extract(post.text)
    reasons = verify_reasons(result["label"], info)
    return {**result, **info, "verify": bool(reasons), "reasons": reasons}


@app.get("/demo")
def demo():
    """বানানো ডেমো পোস্ট। type পাঠাই না, কারণ ধরন বলবে মডেল।"""
    posts = [{k: p[k] for k in ("id", "platform", "user", "text")} for p in DEMO["posts"]]
    return {"label": DEMO["label"], "posts": posts}


class YoutubeLink(BaseModel):
    url: str


@app.post("/youtube")
def youtube(link: YoutubeLink):
    """আসল YouTube কমেন্ট: শুধু id আর লেখা। ধরন বলতে /analyze আলাদা ডাকতে হয়।"""
    try:
        return {"comments": fetch_comments(link.url)}
    except YoutubeError as e:
        raise HTTPException(400, str(e))
