import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Set, Tuple

import networkx as nx

from .base_strategy import BaseStrategy


@dataclass
class FunctionInfo:
    name: str
    file: str
    start_line: int
    end_line: int
    body: str


class CustomStrategy(BaseStrategy):
    _FUNC_DEF_RE = re.compile(
        r'^[\t ]*(?!if\b)(?!for\b)(?!while\b)(?!switch\b)(?!catch\b)(?:[\w\*\&\s]+?)[\t ]+(?P<name>[A-Za-z_]\w*)\s*\([^;]*\)\s*\{',
        re.MULTILINE,
    )

    _CALL_RE = re.compile(r'\b(?P<name>[A-Za-z_]\w*)\s*\(')

    _CALL_BLACKLIST = {
        'if', 'for', 'while', 'switch', 'return', 'sizeof', 'catch', 'new', 'delete',
        'static_cast', 'reinterpret_cast', 'const_cast', 'dynamic_cast',
    }

    SINK_PATTERNS = [
        r'\bstrcpy\s*\(', r'\bgets\s*\(', r'\bsprintf\s*\(',
        r'\bsystem\s*\(', r'\bexec\w*\s*\(', r'\bpopen\s*\(',
        r'\bmemcpy\s*\(', r'\bmemmove\s*\(',
        r'\bstrcat\s*\(', r'\bstrncpy\s*\(', r'\bscanf\s*\(',
        r'\bprintf\s*\(', r'\bfprintf\s*\(', r'\bsprintf\s*\(',
        r'\batoi\s*\(', r'\batol\s*\(', r'\bstrtol\s*\(',
        r'\[\s*\w+\s*\]', r'\*\s*\(\s*\w+\s*\+\s*\w+\s*\)',
    ]

    SOURCE_PATTERNS = [
        r'\bargv\b', r'\bgetenv\s*\(', r'\bfgets\s*\(', r'\bscanf\s*\(',
        r'\brecv\s*\(', r'\bread\s*\(', r'\baccept\s*\(',
        r'\bstdin\b', r'\bfread\s*\(', r'\bgetchar\s*\(',
    ]

    COMPLEXITY_TOKENS = [
        r'\bif\b', r'\bfor\b', r'\bwhile\b', r'\bswitch\b', r'\bcase\b',
        r'&&', r'\|\|',
    ]

    def __init__(self, llm_client=None, max_context_chars: int = 60_000, top_k: int = 12):
        super().__init__(llm_client=llm_client)
        self.max_context_chars = max_context_chars
        self.top_k = top_k

    def _extract_functions_from_file(self, abs_path: str, rel_path: str) -> List[FunctionInfo]:
        content = self.read_file(abs_path)
        if not content:
            return []

        functions: List[FunctionInfo] = []
        for match in self._FUNC_DEF_RE.finditer(content):
            name = match.group('name')
            if name in self._CALL_BLACKLIST:
                continue
            brace_start = match.end() - 1
            start_line = content.count('\n', 0, match.start()) + 1

            depth = 0
            end_idx = None
            for i in range(brace_start, len(content)):
                ch = content[i]
                if ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        end_idx = i
                        break

            if end_idx is None:
                continue

            body = content[match.start():end_idx + 1]
            end_line = content.count('\n', 0, end_idx) + 1
            functions.append(FunctionInfo(name=name, file=rel_path, start_line=start_line, end_line=end_line, body=body))

        return functions

    def _build_call_graph(self, functions: List[FunctionInfo]) -> nx.DiGraph:
        fn_names = {f.name for f in functions}
        g = nx.DiGraph()
        for f in functions:
            g.add_node(f.name)

        for f in functions:
            for call in self._CALL_RE.finditer(f.body):
                callee = call.group('name')
                if callee in self._CALL_BLACKLIST:
                    continue
                if callee in fn_names and callee != f.name:
                    g.add_edge(f.name, callee)

        return g

    def _score_function(self, fn: FunctionInfo) -> int:
        body = fn.body

        sinks = sum(1 for pat in self.SINK_PATTERNS if re.search(pat, body))
        sources = sum(1 for pat in self.SOURCE_PATTERNS if re.search(pat, body))
        complexity = sum(len(re.findall(tok, body)) for tok in self.COMPLEXITY_TOKENS)

        mem = 0
        for pat in [r'\bmalloc\s*\(', r'\bcalloc\s*\(', r'\brealloc\s*\(', r'\bfree\s*\(']:
            mem += len(re.findall(pat, body))

        pointers = len(re.findall(r'\*\s*[A-Za-z_]\w*', body))

        return sinks * 20 + sources * 10 + complexity + mem * 2 + pointers // 5

    def prepare_context(self, target_dir: str) -> Dict[str, Any]:
        files = sorted(self.get_c_cpp_files(target_dir))

        functions: List[FunctionInfo] = []
        for filepath in files:
            relpath = os.path.relpath(filepath, target_dir)
            functions.extend(self._extract_functions_from_file(filepath, relpath))

        if not functions:
            return {
                'context': '',
                'metadata': {
                    'reason': 'no functions detected',
                    'total_files_seen': len(files),
                },
            }

        g = self._build_call_graph(functions)
        fn_by_name = {f.name: f for f in functions}

        ranked = sorted(functions, key=self._score_function, reverse=True)
        seeds = [f.name for f in ranked[: self.top_k]]

        selected: Set[str] = set()
        for seed in seeds:
            if seed not in g:
                continue
            selected.add(seed)
            selected.update(list(g.successors(seed)))
            selected.update(list(g.predecessors(seed)))

        parts: List[str] = []
        total_chars = 0
        truncated = False
        included: List[Dict[str, Any]] = []

        for fn_name in sorted(selected):
            fn = fn_by_name.get(fn_name)
            if not fn:
                continue

            numbered = '\n'.join(
                [
                    f"{fn.start_line + i:6d}: {line}"
                    for i, line in enumerate(fn.body.splitlines())
                ]
            )
            block = (
                f"\n// FILE: {fn.file} (function {fn.name}, lines {fn.start_line}-{fn.end_line})\n"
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
            included.append({'file': fn.file, 'function': fn.name, 'line_range': [fn.start_line, fn.end_line]})

        return {
            'context': ''.join(parts),
            'metadata': {
                'seed_functions': seeds,
                'selected_functions': included,
                'num_functions_total': len(functions),
                'total_chars': total_chars,
                'truncated': truncated,
            },
        }

    def detect_vulnerabilities(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.llm_client:
            raise ValueError('LLM client is required for detect_vulnerabilities')

        system_prompt = (
            'You are a security expert reviewing C/C++ code. '\
            'Identify vulnerabilities and respond ONLY with valid JSON.'
        )

        prompt = (
            'Analyze the following code excerpts (ranked by complexity + risky API usage) for vulnerabilities.\n\n'
            'Return ONLY JSON in the following format (no markdown, no extra text):\n'
            '{"vulnerabilities":[{'
            '"cwe_type":"CWE-XXX",'
            '"description":"...",'
            '"location":{"file":"path","line":123},'
            '"severity":"HIGH|MEDIUM|LOW"'
            '}]}\n\n'
            'If there are no vulnerabilities, return {"vulnerabilities":[]}.\n\n'
            'CODE:\n'
            f"{context.get('context','')}"
        )

        self.last_prompt = prompt
        self.last_system_prompt = system_prompt

        resp = self.llm_client.query(prompt=prompt, system_prompt=system_prompt)
        self.last_llm_response = resp.get('response', '')
        self.last_llm_usage = resp.get('usage', {})

        return self.parse_vulnerabilities_from_llm(self.last_llm_response)
