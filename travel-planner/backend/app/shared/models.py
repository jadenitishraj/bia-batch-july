"""One shared connection: OpenAI by default, or Gemini when selected."""
import os

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

provider = os.getenv('CHAT_PROVIDER', 'openai').strip().lower()
helicone_key = os.getenv('HELICONE_API_KEY')
headers = {'Helicone-Auth': f'Bearer {helicone_key}',
           'Helicone-Omit-Request': 'true', 'Helicone-Omit-Response': 'true'} if helicone_key else {}

if provider == 'gemini':
    api_key = os.getenv('GOOGLE_API_KEY') or os.getenv('GEMINI_API_KEY')
    if helicone_key:
        headers['Helicone-Target-URL'] = 'https://generativelanguage.googleapis.com'
    model = ChatGoogleGenerativeAI(
        model=os.getenv('GEMINI_MODEL', 'gemini-3.1-flash-lite'), api_key=api_key or 'not-configured',
        base_url='https://gateway.helicone.ai' if helicone_key else None, additional_headers=headers,
        vertexai=False, temperature=0, max_tokens=6000, timeout=60, max_retries=0,
    )
elif provider == 'openai':
    api_key = os.getenv('OPENAI_API_KEY')
    model = ChatOpenAI(
        model=os.getenv('OPENAI_MODEL', 'gpt-6-luna'), api_key=api_key or 'not-configured',
        base_url='https://oai.helicone.ai/v1' if helicone_key else None, default_headers=headers,
        reasoning_effort='none', temperature=0, max_tokens=6000, timeout=60, max_retries=0,
    )
else:
    raise ValueError('CHAT_PROVIDER must be openai or gemini.')

configured = bool(api_key)
