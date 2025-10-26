from fastapi import FastAPI, File, UploadFile, HTTPException, Form, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import PyPDF2
import io, os, re, time, json
import openai
from typing import Dict

app = FastAPI(title="ASD Benchmark - Secure PDF Question Generator")

# Allow all origins for simplicity in demo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
RATE_LIMIT_SECONDS = int(os.getenv("RATE_LIMIT_SECONDS", "5"))

openai.api_key = OPENAI_API_KEY

# In-memory rate limiter
last_request_time: Dict[str, float] = {}

def check_rate_limit(client_ip: str):
    now = time.time()
    last = last_request_time.get(client_ip)
    if last and (now - last) < RATE_LIMIT_SECONDS:
        retry_after = RATE_LIMIT_SECONDS - (now - last)
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Try again in {retry_after:.1f}s.",
            headers={"Retry-After": str(int(retry_after))},
        )
    last_request_time[client_ip] = now

async def generate_with_openai(text: str, max_questions=8):
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY not configured on server")
    max_chunk = 24000
    excerpt = text if len(text) <= max_chunk else text[:max_chunk] + "\n\n[TRUNCATED]"
    system = "You generate clear, concise educational questions from text. Return only a JSON array of question strings."
    user = f"Extract or generate up to {max_questions} questions from this text:\n{excerpt}"
    try:
        resp = openai.ChatCompletion.create(
            model=OPENAI_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=1000,
            temperature=0.2,
        )
        out = resp["choices"][0]["message"]["content"].strip()
        start = out.find("[")
        end = out.rfind("]") + 1
        if start != -1 and end != -1:
            arr_text = out[start:end]
            try:
                arr = json.loads(arr_text)
                if isinstance(arr, list):
                    return [str(a).strip() for a in arr]
            except Exception:
                pass
        candidates = re.findall(r"[^\n\r.?!]*\?+", out)
        cleaned = [c.strip() for c in candidates if c.strip()]
        return cleaned[:max_questions] or [out]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OpenAI request failed: {e}")

@app.post("/api/extract-questions")
async def extract_questions(request: Request, file: UploadFile = File(...), max_questions: int = Form(8)):
    # --- Authorization: must be teacher or admin ---
    role = request.headers.get("X-User-Role", "").lower().strip()
    if role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Access denied. Only teachers or admins may use this feature.")

    # --- Rate limiting ---
    client_ip = request.client.host or "unknown"
    check_rate_limit(client_ip)

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    data = await file.read()
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(data))
        text = []
        for p in reader.pages:
            try:
                text.append(p.extract_text() or "")
            except Exception:
                pass
        full = "\n".join(text).strip()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read PDF: {e}")

    if not full:
        raise HTTPException(status_code=400, detail="No readable text found in PDF.")

    # --- Generate questions using OpenAI ---
    questions = await generate_with_openai(full, max_questions=max_questions)
    return JSONResponse({"questions": questions, "source": "openai", "role": role})

# Serve static frontend if present
app.mount("/", StaticFiles(directory="frontend_dist", html=True), name="frontend")
