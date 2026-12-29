# Earthquake Rescue API

FastAPI backend that reads a social media post (Bangla, English or Banglish) and returns its type
(`rescue`, `news`, `irrelevant`), place, needs, urgency and whether it should be verified.

This is the online demo version. The classifier is an int8 ONNX copy (281 MB) of the original
fine-tuned XLM-RoBERTa model (1.1 GB). On 190 sample posts it gave the same label as the original on 189.
That measures agreement with the original model, not accuracy.

| Route | Purpose |
|---|---|
| `POST /analyze` | `{"text": "..."}` → analysis |
| `GET /demo` | Simulated demo posts |
| `POST /youtube` | `{"url": "..."}` → comments of a video |

## Run locally

    pip install -r requirements.txt uvicorn
    python -m uvicorn main:app --port 8000

## Deploy on Vercel

Import this repository and set these environment variables:

- `ALLOWED_ORIGINS`: address of the frontend, e.g. `https://my-site.vercel.app`
- `YOUTUBE_API_KEY`: YouTube Data API key (only for `/youtube`)
