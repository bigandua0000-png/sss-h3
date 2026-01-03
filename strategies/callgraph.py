import os
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx

from .base_strategy import BaseStrategy


@dataclass
class FunctionInfo:
    name: str
    file: str
    start_line: int
    end_line: int
    body: str


class CallGraphStrategy(BaseStrategy):
    SINK_PATTERNS = [
        r'\bstrcpy\s*\(', r'\bstrcat\s*\(', r'\bgets\s*\(', r'\bsprintf\s*\(',
        r'\bmemcpy\s*\(', r'\bmemmove\s*\(',
        r'\bscanf\s*\(', r'\bsscanf\s*\(', r'\bfscanf\s*\(',
        r'\bprintf\s*\(', r'\bfprintf\s*\(',
        r'\bsystem\s*\(', r'\bexec\w*\s*\(', r'\bpopen\s*\(',
        r'\bstrtol\s*\(', r'\batoi\s*\(', r'\batol\s*\(',
    ]

    SOURCE_HINTS = [
        r'\bmain\s*\(', r'\bargv\b', r'\bgetenv\s*\(', r'\bfgets\s*\(', r'\bscanf\s*\(',
        r'\brecv\s*\(', r'\bread\s*\(', r'\baccept\s*\(', r'\bgetenv\s*\(',
        r'\bstdin\b', r'\bfread\s*\(', r'\bgetchar\s*\(',
        r'\bsocket\b', r'\bconnect\b', r'\brecvfrom\b', r'\brecvmsg\b',
        r'\bgetsockopt\b', r'\bsetsockopt\b', r'\bgetsockname\b', r'\bgetpeername\b',
    ]

    _FUNC_DEF_RE = re.compile(
        r'^[\t ]*(?!if\b)(?!for\b)(?!while\b)(?!switch\b)(?!catch\b)(?:[\w\*\&\s]+?)[\t ]+(?P<name>[A-Za-z_]\w*)\s*\([^;]*\)\s*\{',
        re.MULTILINE,
    )

    _CALL_RE = re.compile(r'\b(?P<name>[A-Za-z_]\w*)\s*\(')

    _CALL_BLACKLIST = {
        'if', 'for', 'while', 'switch', 'return', 'sizeof', 'catch', 'new', 'delete',
        'static_cast', 'reinterpret_cast', 'const_cast', 'dynamic_cast',
    }

    def __init__(self, llm_client=None, max_context_chars: int = 60_000, max_path_len: int = 8):
        super().__init__(llm_client=llm_client)
        self.max_context_chars = max_context_chars
        self.max_path_len = max_path_len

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

    def _function_has_pattern(self, fn: FunctionInfo, patterns: List[str]) -> bool:
        for pat in patterns:
            if re.search(pat, fn.body):
                return True
        return False

    def prepare_context(self, target_dir: str) -> Dict[str, Any]:
        files = sorted(self.get_c_cpp_files(target_dir))

        functions: List[FunctionInfo] = []
        for filepath in files:
            relpath = os.path.relpath(filepath, target_dir)
            functions.extend(self._extract_functions_from_file(filepath, relpath))

        g = self._build_call_graph(functions)
        fn_by_name = {f.name: f for f in functions}

        sink_fns = {f.name for f in functions if self._function_has_pattern(f, self.SINK_PATTERNS)}
        source_fns = {f.name for f in functions if self._function_has_pattern(f, self.SOURCE_HINTS)}
        if 'main' in fn_by_name:
            source_fns.add('main')

        selected: Set[str] = set()
        paths: List[List[str]] = []

        for src in sorted(source_fns):
            if src not in g:
                continue
            for sink in sorted(sink_fns):
                if sink not in g:
                    continue
                try:
                    for path in nx.all_simple_paths(g, source=src, target=sink, cutoff=self.max_path_len):
                        paths.append(path)
                        selected.update(path)
                except nx.NetworkXNoPath:
                    continue

        if not selected:
            selected = set(sink_fns)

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
                'selected_functions': included,
                'num_functions_total': len(functions),
                'num_paths': len(paths),
                'paths': paths[:50],
                'total_chars': total_chars,
                'truncated': truncated,
            },
        }

    def detect_vulnerabilities(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        if not self.llm_client:
            raise ValueError('LLM client is required for detect_vulnerabilities')

        system_prompt = (
            'You are a security expert reviewing C/C++ code with call-graph context. '\
            'Identify vulnerabilities and respond ONLY with valid JSON.'
        )

        prompt = (
            'You are given code for functions selected by call-graph path analysis.\n\n'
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
