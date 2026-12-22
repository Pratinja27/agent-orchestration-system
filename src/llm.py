import os
import random
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

load_dotenv()

# Role -> model routing (multi-model routing, swappable per provider later)
MODELS = {
    "supervisor": "gemini-3.5-flash",
    "reviewer": "gemini-3.5-flash",
    "specialist": "gemini-3.5-flash-lite",
}

RETRYABLE_CODES = {429, 500, 503, 504}


class LLMResponse(BaseModel):
    text: str
    model: str
    role: str
    input_tokens: int
    output_tokens: int
    latency_s: float


class LLMClient:
    def __init__(self, role: str, max_retries: int = 5):
        if role not in MODELS:
            raise ValueError(f"Unknown role '{role}'. Choose from {list(MODELS)}")
        self.role = role
        self.model = MODELS[role]
        self.max_retries = max_retries
        self._client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

    def generate(
        self, prompt: str, system: str | None = None, temperature: float = 0.2
    ) -> LLMResponse:
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=temperature
        )
        for attempt in range(self.max_retries + 1):
            start = time.perf_counter()
            try:
                resp = self._client.models.generate_content(
                    model=self.model, contents=prompt, config=config
                )
                usage = resp.usage_metadata
                return LLMResponse(
                    text=resp.text or "",
                    model=self.model,
                    role=self.role,
                    input_tokens=(usage.prompt_token_count or 0) if usage else 0,
                    output_tokens=(usage.candidates_token_count or 0) if usage else 0,
                    latency_s=round(time.perf_counter() - start, 3),
                )
            except errors.APIError as e:
                if e.code not in RETRYABLE_CODES or attempt == self.max_retries:
                    raise
                wait = min(2**attempt + random.random(), 30)
                print(f"[llm] {e.code} on {self.model}, retry {attempt + 1} in {wait:.1f}s")
                time.sleep(wait)