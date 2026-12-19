"""
Solver Agent — Uses RAG context, tool calling (MCP/SymPy), and Gemini/Groq LLMs.
"""

import logging
from typing import List, Optional

from backend.src.agents.mcp_registry import get_mcp_tools
from backend.src.config import settings
from backend.src.services.llm_service import _get_llm, get_agent_llm
from backend.src.services.vector_service import build_pipeline

logger = logging.getLogger("math_assistant.agents.solver")


class SolverAgent:
    """Core mathematical solving engine with optional MCP tool calling."""

    def __init__(self, custom_gemini_key: Optional[str] = None):
        self.name = "SolverAgent"
        self.description = "Solves mathematical problems step-by-step using RAG context and tools."
        self.instructions = "Solve the math problem accurately."
        try:
            self.llm = get_agent_llm(custom_gemini_key=custom_gemini_key)
        except Exception:
            self.llm = _get_llm()

        self.vector_store = build_pipeline()
        self.tools = get_mcp_tools()
        self.executor = None

        try:
            from langchain.agents import AgentExecutor, create_tool_calling_agent
            from langchain_core.prompts import ChatPromptTemplate

            prompt = ChatPromptTemplate.from_messages([
                (
                    "system",
                    "You are an advanced mathematical solver. Provide a clear, step-by-step solution. "
                    "You MUST use the provided tools for differentiation, integration, equation solving, "
                    "simplification, and arithmetic whenever a calculation is needed. Do not guess answers.",
                ),
                (
                    "human",
                    "Question: {query}\n\n"
                    "Relevant Knowledge Base Context:\n{context}\n\n"
                    "Previous Chat Context:\n{history}\n\n"
                    "Student Weak Topics (explain carefully if relevant): {weak_topics}\n\n"
                    "Solution:",
                ),
                ("placeholder", "{agent_scratchpad}"),
            ])

            if settings.use_mcp and hasattr(self.llm, "bind_tools") and self.tools:
                agent = create_tool_calling_agent(self.llm, self.tools, prompt)
                self.executor = AgentExecutor(
                    agent=agent,
                    tools=self.tools,
                    verbose=False,
                    handle_parsing_errors=True,
                    max_iterations=5,
                )
        except Exception as e:
            logger.warning(f"Tool-calling AgentExecutor disabled ({e}); falling back to direct LLM solve.")
            self.executor = None

    def solve(
        self,
        query: str,
        context: str,
        history: str,
        weak_topics: Optional[List[str]] = None,
    ) -> str:
        """Generate a solution based on query, RAG context, history, and weak topics."""
        weak_str = ", ".join(weak_topics) if weak_topics else "None"

        if self.executor is not None:
            try:
                response = self.executor.invoke({
                    "query": query,
                    "context": context,
                    "history": history,
                    "weak_topics": weak_str,
                })
                output = response.get("output", "")
                if output:
                    return output
            except Exception as e:
                logger.error(f"Solver AgentExecutor failed ({e}); falling back to direct LLM.")

        prompt = (
            "You are a mathematical solver. Provide a clear, step-by-step solution.\n\n"
            f"Question: {query}\n\n"
            f"Relevant Knowledge Base Context:\n{context}\n\n"
            f"Previous Chat Context:\n{history}\n\n"
            f"Student Weak Topics (explain clearly if relevant): {weak_str}\n\n"
            "Solution:"
        )

        try:
            if hasattr(self.llm, "invoke"):
                response = self.llm.invoke(prompt)
                return response.content
            return self.llm(prompt)
        except Exception as e:
            logger.error(f"Solver failed: {e}")
            return "I encountered an error while trying to solve this problem."

    def retrieve_context(self, query: str, uid: Optional[str] = None) -> str:
        """Retrieve RAG context for the query, scoped to `uid`."""
        try:
            if not self.vector_store:
                return "No relevant context found."
            try:
                retriever = self.vector_store.as_retriever(k=3, uid=uid)
            except TypeError:
                retriever = self.vector_store.as_retriever(k=3)
            if not retriever:
                return "No relevant context found."
            docs = retriever.invoke(query)
            if not docs:
                return "No relevant context found."
            return "\n\n".join([doc.page_content for doc in docs])
        except Exception as e:
            logger.warning(f"RAG retrieval failed in Solver: {e}")
            return "No relevant context found."
