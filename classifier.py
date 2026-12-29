"""একটি পোস্ট পড়ে বলে সেটা rescue (ডাক), news (খবর) নাকি irrelevant (অপ্রাসঙ্গিক)।
এটা মূল মডেলের ছোট করা (int8 ONNX) রূপ, শুধু অনলাইন ডেমোর জন্য। থিসিসের accuracy মূল মডেলের।
ব্যবহার:  from classifier import classify;  classify("মিরপুরে ৩ জন আটকা, বাঁচান")
"""
import gzip
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL_DIR = Path(__file__).parent / "model"
LABELS = ["rescue", "news", "irrelevant"]          # শেখানোর সময় এই ক্রমেই ছিল, বদলানো যাবে না

tokenizer = Tokenizer.from_str(gzip.decompress((MODEL_DIR / "tokenizer.json.gz").read_bytes()).decode("utf-8"))
tokenizer.no_padding()                             # ফাইলের সেটিং ১২৮ পর্যন্ত pad জোড়ে, তাতে উত্তর ভুল হয়
tokenizer.enable_truncation(128)


def load_model():
    """GitHub-এ ১০০ MB-র বড় ফাইল যায় না, তাই মডেল টুকরো করে রাখা; এখানে জোড়া লাগে।"""
    options = ort.SessionOptions()
    options.enable_cpu_mem_arena = False           # RAM কম লাগে
    data = b"".join(p.read_bytes() for p in sorted(MODEL_DIR.glob("model.onnx.part*")))
    return ort.InferenceSession(data, options, providers=["CPUExecutionProvider"])


session = load_model()


def clean(text):
    """শেখানোর ডেটার মতো করে: লিংক, @নাম, # আর ' বাদ, সব ছোট হাতের।"""
    text = re.sub(r"https?://\S+|www\.\S+|@\w+", " ", text)
    text = re.sub(r"[#'’]", "", text).lower()
    return re.sub(r"\s+", " ", text).strip()


def classify(text):
    ids = np.array([tokenizer.encode(clean(text)).ids], dtype=np.int64)
    logits = session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]
    scores = np.exp(logits - logits.max())
    scores /= scores.sum()
    best = int(scores.argmax())
    return {"label": LABELS[best], "confidence": round(float(scores[best]), 3)}
