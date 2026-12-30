"""All services and models that can be chosen in the chat.

To add a model, add it to MODELS. It must support tools. To add a service, add it to PROVIDERS and
its key to core/config.py. Most services have an OpenAI-compatible API and need no other code.
"""

from app.ai.llm.base import Model, Provider
from app.ai.llm.gemini import GeminiLLM
from app.ai.llm.groq import GroqLLM

PROVIDERS = [
    Provider(
        id="groq",
        name="Groq",
        base_url="https://api.groq.com/openai/v1",
        key_setting="GROQ_API_KEY",
        llm=GroqLLM,
    ),
    Provider(
        id="gemini",
        name="Gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        key_setting="GEMINI_API_KEY",
        llm=GeminiLLM,
    ),
]

# In the order of the menu
MODELS = [
    Model(
        id="openai/gpt-oss-120b",
        provider_id="groq",
        name="GPT-OSS 120B",
        description="Careful answers and long documents",
    ),
    Model(
        id="openai/gpt-oss-20b",
        provider_id="groq",
        name="GPT-OSS 20B",
        description="Quick replies to everyday questions",
    ),
    Model(
        id="gemini-3.5-flash-lite",
        provider_id="gemini",
        name="Gemini 3.5 Flash-Lite",
        description="Long chats and many questions",
    ),
    Model(  # may be shut down from May 7, 2027
        id="gemini-3.1-flash-lite",
        provider_id="gemini",
        name="Gemini 3.1 Flash-Lite",
        description="A second opinion",
    ),
]

# The only model in LLM_MODE=mock
MOCK_MODEL = Model(
    id="mock", provider_id="mock", name="Test mode", description="Prepared replies without AI"
)
