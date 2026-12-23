import os

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is not configured")

# Gemini is sometimes overloaded for a moment. Try up to three more times, after
# about 1, 2 and 4 seconds. Error 429 (limit reached) is left out on purpose:
# trying again would only use up more of the free quota.
RETRY_OPTIONS = types.HttpRetryOptions(
    attempts=4,
    initial_delay=1,
    exp_base=2,
    http_status_codes=[500, 502, 503, 504],
)

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(retry_options=RETRY_OPTIONS),
)
