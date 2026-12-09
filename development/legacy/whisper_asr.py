import os
import time
import traceback
from openai import OpenAI
from dotenv import load_dotenv

from backend.cancel import is_cancelled, interruptible_sleep

load_dotenv()


class EmptyResponseError(Exception):
    pass


class AIClient:
    FALLBACK_MODELS = [
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "google/gemma-4-26b-a4b-it:free",
        "nvidia/nemotron-3.5-lightning:free",
        "poolside/laguna-s-2.1:free",
        "thinkingmachines/inkling:free",
        "dots-studio/dots-3-note-preview:free",
    ]

    def __init__(self, model_id: str = None):
        api_key = os.getenv("OPENROUTER_API_KEY")
        self.primary_model = model_id or os.getenv("MODEL_NAME", "nvidia/nemotron-3-ultra-550b-a55b:free")
        print(f"[AI] Initializing. Primary model: {self.primary_model}", flush=True)
        print(f"[AI] API key loaded: {'Yes' if api_key else 'No'}", flush=True)
        if not api_key:
            raise ValueError("OPENROUTER_API_KEY not found in .env file. Please set this variable.")
        self.client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

    def _extract_content(self, response) -> str:
        choices = getattr(response, "choices", None)
        if not choices:
            raise EmptyResponseError("Provider returned an empty response (choices=null).")
        message = getattr(choices[0], "message", None)
        if message is None:
            raise EmptyResponseError("Provider returned a choice with no message.")
        content = getattr(message, "content", None)
        if not content or not str(content).strip():
            content = getattr(message, "reasoning", None)
        if not content or not str(content).strip():
            raise EmptyResponseError("Provider returned an empty message content.")
        return str(content)

    def _call_once(self, model_id, system_prompt, user_prompt, max_retries=2):
        last_error = None
        for attempt in range(1, max_retries + 1):
            if is_cancelled():
                raise RuntimeError("[CANCELLED] by user")
            try:
                print(f"[AI]     -> attempt {attempt}/{max_retries} with {model_id} ...", flush=True)
                start_time = time.time()
                response = self.client.chat.completions.create(
                    model=model_id,
                    messages=[
                        {'role': 'system', 'content': system_prompt},
                        {'role': 'user', 'content': user_prompt},
                    ],
                    temperature=0.2, max_tokens=4096, top_p=0.9, timeout=180,
                )
                content = self._extract_content(response)
                print(f"[AI]     -> success in {time.time() - start_time:.1f}s ({len(content)} chars)", flush=True)
                return content
            except EmptyResponseError as e:
                last_error = str(e)
                wait_time = 8 * attempt
                print(f"[AI]     -> empty response on attempt {attempt}. Waiting {wait_time}s ...", flush=True)
                interruptible_sleep(wait_time)
                continue
            except Exception as e:
                last_error = str(e)
                err = last_error.lower()
                if 'rate limit' in err or '429' in err or 'quota' in err:
                    wait_time = 10 * attempt
                    print(f"[AI]     -> rate limit on attempt {attempt}. Waiting {wait_time}s ...", flush=True)
                    interruptible_sleep(wait_time)
                    continue
                if '402' in err or 'credit' in err or 'insufficient' in err or 'payment' in err:
                    raise RuntimeError("OpenRouter credit issue detected. Models ending in ':free' do NOT require credits.")
                if 'timeout' in err or 'timed out' in err:
                    print(f"[AI]     -> timeout on attempt {attempt}. Retrying ...", flush=True)
                    interruptible_sleep(3)
                    continue
                if any(k in err for k in ['not found', 'unavailable', '404', 'no endpoints', 'decommissioned']):
                    raise RuntimeError(f"Model `{model_id}` is not available on OpenRouter right now.")
                print(f"[AI]     -> non-retryable error: {last_error}", flush=True)
                break
        raise RuntimeError(last_error or "Unknown error")

    def generate_forensic_report(self, user_prompt: str) -> str:
        from config.prompts import SYSTEM_PROMPT
        try_order = [self.primary_model]
        for m in self.FALLBACK_MODELS:
            if m not in try_order:
                try_order.append(m)
            if len(try_order) >= 3:
                break
        print(f"[AI] Auto-fallback plan: up to {len(try_order)} models", flush=True)

        last_error = None
        for i, model_id in enumerate(try_order, 1):
            if is_cancelled():
                return "[CANCELLED] Analysis stopped by user."
            try:
                content = self._call_once(model_id, SYSTEM_PROMPT, user_prompt)
                if model_id != self.primary_model:
                    content = (f"> **Note:** Primary model `{self.primary_model}` was unavailable. "
                               f"This report was generated using fallback model `{model_id}`.\n\n") + content
                    print(f"[AI] Used FALLBACK model: {model_id}", flush=True)
                else:
                    print(f"[AI] Used PRIMARY model: {model_id}", flush=True)
                return content
            except Exception as e:
                last_error = str(e)
                if '[CANCELLED]' in last_error:
                    return "[CANCELLED] Analysis stopped by user."
                print(f"[AI]   [{i}/{len(try_order)}] FAILED: {last_error}", flush=True)
                continue

        return (f"[ERROR] AI API Error: All {len(try_order)} attempted models failed. Last error: {last_error}. "
                f"This usually means the OpenRouter free-tier quota for today is exhausted "
                f"(resets daily at 08:00 MYT / 00:00 UTC) or all upstream providers are congested.")