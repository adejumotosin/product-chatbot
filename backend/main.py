from fastapi import FastAPI
from pydantic import BaseModel
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import aiohttp, asyncio, re
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from typing import List, Dict

app = FastAPI()

# ------------------------
# Open-source LLM setup (CPU-friendly)
# ------------------------
MODEL_NAME = "TheBloke/WizardLM-7B-1.0-GPTQ"  # smaller GPTQ model
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
model = AutoModelForCausalLM.from_pretrained(MODEL_NAME, device_map="auto", trust_remote_code=True)
llm = pipeline("text-generation", model=model, tokenizer=tokenizer, device_map="auto")

# ------------------------
# Memory for multi-turn conversation
# ------------------------
memory: Dict[str, List[Dict]] = {}  # product_name -> list of Q&A dicts

# ------------------------
# Request model
# ------------------------
class QuestionRequest(BaseModel):
    product_name: str
    question: str

# ------------------------
# Async web search
# ------------------------
async def search_web(query: str, top_n: int = 5):
    url = f"https://duckduckgo.com/html/?q={query.replace(' ', '+')}"
    headers = {"User-Agent": "Mozilla/5.0"}
    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as resp:
            text = await resp.text()
            soup = BeautifulSoup(text, "html.parser")
            results = [a['href'] for a in soup.select("a.result__a")[:top_n]]
            return results

# ------------------------
# Async Playwright fetch
# ------------------------
async def fetch_dynamic_page(url: str, max_chars=2000):
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(url)
            await page.wait_for_load_state("networkidle")
            html = await page.content()
            await browser.close()
            soup = BeautifulSoup(html, "html.parser")
            text = soup.get_text(separator="\n")
            return text[:max_chars]
    except:
        return ""

# ------------------------
# Chunking utility
# ------------------------
def chunk_text(text: str, max_tokens=500):
    words = text.split()
    chunks = []
    for i in range(0, len(words), max_tokens):
        chunks.append(" ".join(words[i:i+max_tokens]))
    return chunks

# ------------------------
# Generate answer using context & memory
# ------------------------
def generate_answer(context_chunks: List[str], question: str, history: List[Dict]):
    context_text = "\n\n".join(context_chunks)
    conv_history = "\n".join([f"Q: {m['question']}\nA: {m['answer']}" for m in history])
    prompt = f"""
You are a helpful product assistant AI. Use the context below to answer the question. Include inline sources like [1], [2].
Context: {context_text}
Conversation History:
{conv_history}
User Question: {question}
Answer clearly and concisely.
"""
    result = llm(prompt, max_new_tokens=400, do_sample=True, temperature=0.7)[0]['generated_text']
    match = re.search(r"(Answer:)?(.*)", result, re.DOTALL)
    return match.group(2).strip() if match else result

# ------------------------
# API endpoint
# ------------------------
@app.post("/chat")
async def chat(req: QuestionRequest):
    if req.product_name not in memory:
        memory[req.product_name] = []

    urls = await search_web(req.product_name)
    tasks = [fetch_dynamic_page(url) for url in urls]
    pages_text = await asyncio.gather(*tasks)

    context_chunks = []
    sources = []
    for idx, text in enumerate(pages_text):
        if text:
            context_chunks.extend(chunk_text(text))
            sources.append(f"[{idx+1}] {urls[idx]}")

    answer = generate_answer(context_chunks, req.question, memory[req.product_name])
    memory[req.product_name].append({"question": req.question, "answer": answer, "sources": sources})

    return {"answer": answer, "sources": sources}

