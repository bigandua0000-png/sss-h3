import os
import re
from typing import Any, Dict, List, Tuple

from .base_strategy import BaseStrategy


class PatternBasedStrategy(BaseStrategy):
    DANGEROUS_PATTERNS = {
        'CWE-120': [r'\bstrcpy\s*\(', r'\bgets\s*\(', r'\bsprintf\s*\('],
        'CWE-78': [r'\bsystem\s*\(', r'\bexec\w*\s*\(', r'\bpopen\s*\('],
        'CWE-416': [r'\bfree\s*\('],
        'CWE-125': [r'\bmemcpy\s*\(', r'\bmemmove\s*\('],
        'CWE-119': [r'\bstrcat\s*\(', r'\bstrncpy\s*\(', r'\bscanf\s*\(', r'\bsscanf\s*\('],
        'CWE-134': [r'\bprintf\s*\(', r'\bfprintf\s*\('],
        'CWE-20': [r'\batoi\s*\(', r'\batol\s*\(', r'\bstrtol\s*\(', r'\bstrtoul\s*\('],
    }

    def __init__(self, llm_client=None, context_window_lines: int = 30, max_context_chars: int = 60_000):
        super().__init__(llm_client=llm_client)
        self.context_window_lines = context_window_lines
        self.max_context_chars = max_context_chars

    def _find_matches(self, lines: List[str]) -> List[Tuple[int, str]]:
        matches: List[Tuple[int, str]] = []
        for idx, line in enumerate(lines, start=1):
            for cwe, pats in self.DANGEROUS_PATTERNS.items():
                for pat in pats:
                    if re.search(pat, line):
                        matches.append((idx, cwe))
                        break
        return matches

    def prepare_context(self, target_dir: str) -> Dict[str, Any]:
        files = sorted(self.get_c_cpp_files(target_dir))
        parts: List[str] = []
        included: List[Dict[str, Any]] = []
        total_chars = 0
        truncated = False

        for filepath in files:
            relpath = os.path.relpath(filepath, target_dir)
            content = self.read_file(filepath)
            if not content:
                continue

            lines = content.splitlines()
            matches = self._find_matches(lines)
            if not matches:
                continue

            windows: List[Tuple[int, int, str]] = []
            for line_no, cwe in matches:
                start = max(1, line_no - self.context_window_lines)
                end = min(len(lines), line_no + self.context_window_lines)
                windows.append((start, end, cwe))

            windows.sort(key=lambda x: x[0])
            merged: List[Tuple[int, int, List[str]]] = []
            for start, end, cwe in windows:
                if not merged or start > merged[-1][1] + 1:
                    merged.append((start, end, [cwe]))
                else:
                    prev_start, prev_end, cwes = merged[-1]
                    merged[-1] = (prev_start, max(prev_end, end), cwes + [cwe])

            for start, end, cwes in merged:
                snippet_lines = lines[start - 1:end]
                numbered = '\n'.join([f"{i:6d}: {l}" for i, l in enumerate(snippet_lines, start=start)])
                block = (
                    f"\n// FILE: {relpath} (lines {start}-{end})\n"
                    f"// MATCHED_CWES: {sorted(set(cwes))}\n"
                    f"{numbered}\n"
                )

                if total_chars + len(block) > self.max_context_chars:
                    remaining = self.max_context_chars - total_chars
                    if remaining > 0:
                        parts.append(block[:remaining])
                    truncated = True
                    break

                parts.append(block)
                total_chars += len(block)
                included.append({'file': relpath, 'line_range': [start, end], 'matched_cwes': sorted(set(cwes))})

            if truncated:
                break

        return {
            'context': ''.join(parts),
            'metadata': {
                'windows': included,
                'total_files_seen': len(files),
                'total_chars': total_chars,
                'truncated': truncated,
                'patterns': self.DANGEROUS_PATTERNS,
            },
        }

    def detect_vulnerabilities(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.llm_client:
            raise ValueError('LLM client is required for detect_vulnerabilities')

        system_prompt = (
            'You are a security expert reviewing C/C++ code excerpts. '\
            'Identify vulnerabilities present in the provided snippets. '\
            'Respond ONLY with valid JSON.'
        )

        prompt = (
            'Analyze the following snippets for vulnerabilities.\n\n'
            'Return ONLY JSON in the following format (no markdown, no extra text):\n'
            '{"vulnerabilities":[{'
            '"cwe_type":"CWE-XXX",'
            '"description":"...",'
            '"location":{"file":"path","line":123},'
            '"severity":"HIGH|MEDIUM|LOW"'
            '}]}\n\n'
            'If there are no vulnerabilities, return {"vulnerabilities":[]}.\n\n'
            'SNIPPETS:\n'
            f"{context.get('context','')}"
        )

        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt)
        self.last_llm_response = resp.get('response', '')
        self.last_llm_usage = resp.get('usage', {})

        return self.parse_vulnerabilities_from_llm(self.last_llm_response)
