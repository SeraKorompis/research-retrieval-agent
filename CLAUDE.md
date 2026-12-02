# research-retrieval-agent

A generic tool-calling research agent that can search any collection of documents.
Public demo uses academic papers; there's an option for private local research material.

## Working rules

- **Explain every change and why.** Before writing code, show a plan and get agreement.
- **Do not write the agent loop in `agent.py` or the system prompt.** Those are mine to
  write. You may explain concepts, discuss design, and review my code — but don't write
  those two things for me.
- **Environment**: Windows, PowerShell. Python 3.12 via conda env `rra`. Always use
  `python -m pip`, never bare `pip`.
- **LLM**: Gemini free tier via the `google-genai` SDK.
- **Never commit**: `.env`, `chroma_db/`, or anything inside `collections/*/` (these hold
  fetched/private source documents and generated indexes, not code).
- **Keep it simple**: no plugin system, no abstract base classes, no speculative
  abstractions — only add structure when the current requirements actually need it.
