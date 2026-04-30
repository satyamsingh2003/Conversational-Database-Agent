import os
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage
from langchain_tavily import TavilySearch
from langchain.agents import create_agent
from dotenv import load_dotenv
load_dotenv()
from app.tools.db_tools import get_db_tools

VLLM_URL   = os.getenv("VLLM_URL", "https://negligible-incurrable-liz.ngrok-free.dev/v1")
VLLM_MODEL = os.getenv("VLLM_MODEL", "cyankiwi/Qwen3-4B-Thinking-2507-AWQ-4bit")

llm = ChatOpenAI(
    model=VLLM_MODEL,
    base_url=VLLM_URL,
    api_key=os.getenv("VLLM_API_KEY", "dummy"),
    temperature=0,
)

tools = [TavilySearch(max_results=3)] + get_db_tools()

SYSTEM_PROMPT = """You are a helpful AI assistant with access to tools.

1. Web Search — use web search for current events or anything outside your training data.

2. Database Operations — follow these STRICT rules:

   READ (no confirmation needed):
   - List tables    → list_tables
   - Show structure → get_table_schema
   - Query records  → read_records

   WRITE (MUST follow 2-step confirmation):
   Step A — call request_* tool first. NEVER execute SQL directly.
   - Create → request_create_table(sql)
   - Insert → get_table_schema first, then request_insert_record("tablename|||INSERT SQL")
   - Update → request_update_record(sql)
   - Delete → request_delete_record(sql)

   Step B — only call confirmed_execute(sql) if user replies 'yes'.
             If user replies 'no', cancel.

3. General Chat — answer from your own knowledge.
"""

# created once at startup
agent = create_agent(
    model=llm,
    tools=tools,
    system_prompt=SYSTEM_PROMPT,
)

_sessions: dict = {}


def _get_history(session_id: str) -> list:
    if session_id not in _sessions:
        _sessions[session_id] = []
    return _sessions[session_id]


def run_agent(message: str, session_id: str = "default") -> str:
    history = _get_history(session_id)

    result = agent.invoke({
        "messages": history + [HumanMessage(content=message)]
    })

    final_answer = result["messages"][-1].content

    # save turn to history
    history.append(HumanMessage(content=message))
    history.append(AIMessage(content=final_answer))

    # sliding window — keep last 10 turns (20 messages)
    if len(history) > 20:
        _sessions[session_id] = history[-20:]

    return final_answer