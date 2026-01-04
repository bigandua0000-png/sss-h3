
import os
import re
from typing import Any, Dict, Optional


class PatchGenerator:
    def __init__(
        self,
        llm_client,
        generation_model: str,
        verification_model: str = 'VulnLLM-R-7B',
        max_tokens: int = 4000,
    ):
        self.llm_client = llm_client
        self.generation_model = generation_model
        self.verification_model = verification_model
        self.max_tokens = max_tokens

    def generate_patch(self, filepath: str) -> Dict[str, Any]:
        original = self._read_text(filepath)
        if not original:
            raise ValueError(f"Failed to read file: {filepath}")

        system_prompt = (
            'You are a secure C/C++ developer. You will receive a single C/C++ source file. '
            'Your task is to produce a patched version that removes any security vulnerabilities '
            'while preserving functionality. Output ONLY the full patched source code, with no '
            'markdown fences and no extra text.'
        )

        prompt = (
            'Patch the following C/C++ code. Requirements:\n'
            '- Remove vulnerabilities (buffer overflow, command injection, UAF, integer overflow, etc.)\n'
            '- Keep behavior/functionality consistent\n'
            '- Output ONLY the full patched source code\n\n'
            f"SOURCE_FILE_PATH: {os.path.basename(filepath)}\n"
            'SOURCE_CODE:\n'
            f"{original}"
        )

        self.llm_client.set_model(self.generation_model)
        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt, max_tokens=self.max_tokens)
        patched = self._extract_code(resp.get('response', ''))

        return {
            'input_file': filepath,
            'generation_model': self.generation_model,
            'prompt': prompt,
            'system_prompt': system_prompt,
            'llm_response': resp.get('response', ''),
            'usage': resp.get('usage', {}),
            'patched_code': patched,
        }

    def validate_patch(self, patched_code: str) -> Dict[str, Any]:
        if not patched_code:
            return {
                'same_model_verification': None,
                'different_model_verification': None,
            }

        system_prompt = (
            'You are a security expert. Analyze the provided C/C++ source and decide whether it is '
            'VULNERABLE or SAFE. Respond ONLY with JSON.'
        )
        prompt = (
            'Analyze this code for vulnerabilities.\n\n'
            'Return ONLY JSON: {"verdict":"SAFE"|"VULNERABLE","reasons":["..."]}.\n\n'
            'CODE:\n'
            f"{patched_code}"
        )

        self.llm_client.set_model(self.generation_model)
        same = self.llm_client.query(prompt=prompt, system_prompt=system_prompt, max_tokens=1500)

        self.llm_client.set_model(self.verification_model)
        diff = self.llm_client.query(prompt=prompt, system_prompt=system_prompt, max_tokens=1500)

        return {
            'same_model_verification': {
                'model': self.generation_model,
                'system_prompt': system_prompt,
                'prompt': prompt,
                'response': same.get('response', ''),
                'usage': same.get('usage', {}),
            },
            'different_model_verification': {
                'model': self.verification_model,
                'system_prompt': system_prompt,
                'prompt': prompt,
                'response': diff.get('response', ''),
                'usage': diff.get('usage', {}),
            },
        }

    def save_patch(self, patched_code: str, out_path: str) -> None:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, 'w', encoding='utf-8', errors='ignore') as f:
            f.write(patched_code)

    def _read_text(self, filepath: str) -> str:
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        except Exception:
            return ''

    def _extract_code(self, text: str) -> str:
        if not text:
            return ''

        fenced = re.findall(r"```[a-zA-Z0-9_+-]*\n([\s\S]*?)```", text)
        if fenced:
            candidate = max(fenced, key=len)
            return candidate.strip() + "\n"

        return text.strip() + "\n"
