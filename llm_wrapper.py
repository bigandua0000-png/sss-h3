import os
import time
import requests
from typing import Dict, Optional


class LLMClient:
    """Client for course LLM API server."""

    DEFAULT_API_URL = "https://llmgw.s4lab.ir"
    OPENROUTER_API_URL = "https://openrouter.ai/api/v1"
    AVAILABLE_MODELS = ['VulnLLM-R-7B', 'DeepSeek-V3.1', 'GPT-OSS-120B', 'Qwen3-32B']

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = 'VulnLLM-R-7B',
        api_url: Optional[str] = None,
        provider: str = 'course',
        debug: bool = False,
    ):
        self.provider = provider
        self.debug = debug

        if self.provider == 'openrouter':
            self.api_key = api_key or os.environ.get('OPENROUTER_API_KEY')
        else:
            self.api_key = api_key or os.environ.get('API_TOKEN')

        if not self.api_key:
            raise ValueError("API key required. Set API_TOKEN/OPENROUTER_API_KEY env var or pass api_key parameter.")

        if self.provider != 'openrouter' and model not in self.AVAILABLE_MODELS:
            raise ValueError(f"Invalid model: {model}")

        self.model = model

        if self.provider == 'openrouter':
            self.api_url = (api_url or os.environ.get('OPENROUTER_API_URL') or self.OPENROUTER_API_URL).rstrip('/')
        else:
            self.api_url = (api_url or os.environ.get('API_URL') or self.DEFAULT_API_URL).rstrip('/')

        self.session = requests.Session()

        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
        }
        if self.provider == 'openrouter':
            referer = os.environ.get('OPENROUTER_HTTP_REFERER')
            title = os.environ.get('OPENROUTER_APP_TITLE')
            if referer:
                headers['HTTP-Referer'] = referer
            if title:
                headers['X-Title'] = title

        self.session.headers.update(headers)

    def query(self, prompt: str, system_prompt: Optional[str] = None,
              temperature: float = 0.7, max_tokens: int = 1000) -> Dict:
        """Send query to LLM and get response."""

        # Conservative cap to avoid exceeding context window
        # Rough heuristic: assume 1 token ~ 4 chars; leave margin for system+overhead
        # Use model-specific context limits
        model_limits = {
            'Qwen3-32B': 30000,
        }
        model_context_window = model_limits.get(self.model, 32768)
        estimated_input_tokens = (len(prompt) + len(system_prompt or "")) // 4
        max_allowed = model_context_window - estimated_input_tokens - 256  # 256 token margin
        max_tokens = min(max_tokens, max(1, max_allowed))

        # TODO: Update payload structure based on actual API specification
        payload = {
            'model': self.model,
            'messages': [],
            'temperature': temperature,
            'max_tokens': max_tokens
        }

        if system_prompt:
            payload['messages'].append({'role': 'system', 'content': system_prompt})

        payload['messages'].append({'role': 'user', 'content': prompt})

        endpoint = f"{self.api_url}/chat/completions" if self.provider == 'openrouter' else f"{self.api_url}/v1/chat/completions"

        if self.debug:
            import sys
            print(f"[DEBUG] Provider: {self.provider}, Model: {self.model}, Endpoint: {endpoint}", file=sys.stderr)
            print(f"[DEBUG] Payload keys: {list(payload.keys())}", file=sys.stderr)
            if 'messages' in payload:
                print(f"[DEBUG] Messages count: {len(payload['messages'])}", file=sys.stderr)
                print(f"[DEBUG] System prompt present: {'system' in {m['role'] for m in payload['messages']}}", file=sys.stderr)
                print(f"[DEBUG] User prompt length: {len(payload['messages'][-1]['content'])}", file=sys.stderr)

        last_err = None
        for attempt in range(1, 6):
            try:
                response = self.session.post(endpoint, json=payload, timeout=120)
                response.raise_for_status()
                last_err = None
                break
            except requests.RequestException as e:
                last_err = e
                retryable = True
                status = getattr(getattr(e, 'response', None), 'status_code', None)
                if status is not None and status < 500 and status not in (408, 429):
                    retryable = False

                if not retryable or attempt == 5:
                    resp_text = getattr(getattr(e, 'response', None), 'text', '')
                    raise RuntimeError(f"LLM request failed: {e}. Response text: {resp_text}") from e

                time.sleep(min(2 ** (attempt - 1), 10))

        if last_err is not None:
            raise RuntimeError(f"LLM request failed: {last_err}") from last_err

        result = response.json()
        return {
            'response': result.get('choices', [{}])[0].get('message', {}).get('content', ''),
            'model': self.model,
            'usage': result.get('usage', {})
        }

    def set_model(self, model: str):
        """Change model."""
        if self.provider != 'openrouter' and model not in self.AVAILABLE_MODELS:
            raise ValueError(f"Invalid model: {model}")
        self.model = model
