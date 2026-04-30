Designed a multi-step LangGraph agent workflow that routes messages, selects the
right DB tool, generates SQL, executes it, and returns human-readable responses.
Built custom LangChain tools for each CRUD operation on MySQL via SQLAlchemy,
enabling safe and structured DB access from natural language.
Integrated Tavily web-search as an additional agent tool to supplement database
responses with live external data.
Implemented multi-turn conversation memory and context management so the agent
retains state across full chat sessions.
Developed a FastAPI /chat endpoint with structured responses; containerized via
Docker with twelve-factor config compliance.


<img width="1364" height="636" alt="image" src="https://github.com/user-attachments/assets/a1af0930-1220-46e6-a56a-0794f8621a71" />
