from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse


from app.schemas import ChatRequest, ChatResponse
from app.agent import run_agent

app = FastAPI(
    title="LangChain Chat API",
    description="AI chat with web search and database CRUD tools",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
@app.get("/home")
async def frontend():
    return FileResponse("static/index.html")

@app.get("/")
async def health():
    return {"status": "ok", "message": "LangChain Chat API is running"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Send a message to the AI agent.
    
    - General questions → answered directly from LLM knowledge
    - Current events / unknown facts → web search via Tavily
    - 'create a table', 'insert data', 'show records', etc. → database tools
    """
    try:
        reply = run_agent(message=request.message, session_id=request.session_id)
        return ChatResponse(reply=reply, session_id=request.session_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))