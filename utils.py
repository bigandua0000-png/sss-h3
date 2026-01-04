import json
import re
from typing import Any, Optional


def parse_json_fallback(text: Optional[str]) -> Any:
    """
    Robust JSON parser that handles markdown fences, duplicate blocks,
    and minor syntax errors.
    """
    if not text:
        return None

    # Strip markdown fences and common wrappers
    text = text.strip()
    if '```json' in text:
        # Extract the first JSON block if multiple present
        parts = text.split('```json')
        if len(parts) > 1:
            after = parts[1]
            if '```' in after:
                text = after.split('```')[0].strip()
            else:
                text = after.strip()
        else:
            text = parts[0].strip()
    elif text.startswith('```'):
        parts = text.split('```')
        if len(parts) >= 2:
            text = parts[1].strip()
    elif text.endswith('```'):
        text = text[:-3].strip()

    # Fix common malformed keys (e.g., "121:" -> "\"121\":")
    text = re.sub(r'^\s*(\d+):\s*', r'"\1": ', text, flags=re.MULTILINE)

    try:
        return json.loads(text)
    except Exception:
        # Fallback: extract JSON object from anywhere in text
        match = re.search(r'\{[\s\S]*\}', text)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except Exception:
            return None
