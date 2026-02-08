import os
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain_community.tools import DuckDuckGoSearchRun
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

# --------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------

MODEL_NAME = "openai/gpt-oss-120b:free"  # tool capable model

BASE_URL = os.getenv("OPENROUTER_BASE", "https://openrouter.ai/api/v1")
API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()

if not API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY must be set in .env")

# --------------------------------------------------------------------
# Create LangChain LLM
# --------------------------------------------------------------------

def create_llm():
    return ChatOpenAI(
        openai_api_key=API_KEY,
        openai_api_base=BASE_URL,
        model_name=MODEL_NAME
    )

# --------------------------------------------------------------------
# Official DuckDuckGo Tool (from docs you pasted)
# --------------------------------------------------------------------

search_tool = DuckDuckGoSearchRun()

TOOLS = [search_tool]

# --------------------------------------------------------------------
# Check if Model Supports Tool Calling
# --------------------------------------------------------------------

def model_supports_tool_calling(llm: ChatOpenAI) -> bool:
    try:
        llm.bind_tools(TOOLS)

        response = llm.invoke([
            SystemMessage(content="You are a test assistant."),
            HumanMessage(content="Search for '2 + 2' using the tool.")
        ])

        if hasattr(response, "tool_calls") and response.tool_calls:
            return True

        return False

    except Exception as e:
        print(f"[Tool Support Check] {e}")
        return False

# --------------------------------------------------------------------
# Main Function
# --------------------------------------------------------------------

def run_message(user_message: str):

    llm = create_llm()

    supports_tools = model_supports_tool_calling(llm)

    print(f"\n🔍 Tool calling supported by model? -> {supports_tools}\n")

    if supports_tools:
        print("✅ Using DuckDuckGo search agent...\n")

        agent = create_agent(
            model=llm,
            tools=TOOLS,
            system_prompt="You are a helpful assistant. Use DuckDuckGo search when needed."
        )

        result = agent.invoke(
            {"messages": [
                {"role": "user", "content": user_message}
            ]}
        )

        return result["output"]

    else:
        print("⚠ Model does NOT support tools – fallback to normal chat\n")

        response = llm.invoke([
            SystemMessage(content="You are a helpful assistant."),
            HumanMessage(content=user_message)
        ])

        return response.content


# --------------------------------------------------------------------
# Example Usage
# --------------------------------------------------------------------

if __name__ == "__main__":

    print("\n--- Web Search Example ---")
    print(run_message("Search DuckDuckGo for the latest news about OpenAI."))

    print("\n--- Normal Question ---")
    print(run_message("Explain what a stack data structure is."))
