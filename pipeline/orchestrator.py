import os
from typing import Any, Dict, List, Tuple

from .base_pipeline import BasePipeline
from .stage1_triage import Stage1Triage
from .stage2_analysis import Stage2Analysis
from .stage3_verify import Stage3Verify


class PipelineOrchestrator(BasePipeline):
    def __init__(self, llm_client=None, max_context_chars: int = 60_000):
        super().__init__(llm_client=llm_client)
        self.max_context_chars = max_context_chars
        self.stage1 = Stage1Triage(llm_client=llm_client)
        self.stage2 = Stage2Analysis(llm_client=llm_client)
        self.stage3 = Stage3Verify(llm_client=llm_client)

    def stage1_triage(self, code: str) -> Dict[str, Any]:
        return self.stage1.run(code_context=code)

    def stage2_analysis(self, triage_results: Dict[str, Any]) -> Dict[str, Any]:
        focused_context = triage_results.get('focused_context', '')
        triage_payload = {'suspicious_locations': triage_results.get('suspicious_locations', [])}
        return self.stage2.run(triage_results=triage_payload, focused_context=focused_context)

    def stage3_verification(self, analysis_results: Dict[str, Any]) -> Dict[str, Any]:
        code_context = analysis_results.get('code_context', '')
        analysis_payload = {'confirmed_vulnerabilities': analysis_results.get('confirmed_vulnerabilities', [])}
        return self.stage3.run(analysis_results=analysis_payload, code_context=code_context)

    def run(self, target_dir: str) -> Dict[str, Any]:
        """Convenient alias for run_on_directory."""
        return self.run_on_directory(target_dir)

    def run_on_directory(self, target_dir: str) -> Dict[str, Any]:
        code_context, index = self._read_code_from_directory(target_dir)

        stage1 = self.stage1_triage(code_context)

        focused_context = self._build_focused_context(target_dir, stage1.get('suspicious_locations', []), index)
        stage1['focused_context'] = focused_context

        stage2 = self.stage2_analysis(stage1)
        stage2['code_context'] = focused_context

        stage3 = self.stage3_verification(stage2)

        return {
            'stage1_results': stage1,
            'stage2_results': stage2,
            'stage3_results': stage3,
            'final_vulnerabilities': stage3.get('verified_vulnerabilities', []),
        }

    def _get_c_cpp_files(self, target_dir: str) -> List[str]:
        exts = ('.c', '.cc', '.cpp', '.cxx', '.h', '.hpp')
        out: List[str] = []
        for root, _, files in os.walk(target_dir):
            for f in files:
                if f.lower().endswith(exts):
                    out.append(os.path.join(root, f))
        return sorted(out)

    def _read_file_lines(self, filepath: str) -> List[str]:
        try:
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read().splitlines()
        except Exception:
            return []

    def _read_code_from_directory(self, target_dir: str) -> Tuple[str, Dict[str, Any]]:
        files = self._get_c_cpp_files(target_dir)
        parts: List[str] = []
        total = 0
        index: Dict[str, Any] = {'files': {}}

        for fp in files:
            rel = os.path.relpath(fp, target_dir)
            lines = self._read_file_lines(fp)
            index['files'][rel] = {'abs': fp, 'num_lines': len(lines)}

            numbered = '\n'.join([f"{i:6d}: {line}" for i, line in enumerate(lines, start=1)])
            block = f"\n// FILE: {rel}\n{numbered}\n"

            if total + len(block) > self.max_context_chars:
                remaining = self.max_context_chars - total
                if remaining > 0:
                    parts.append(block[:remaining])
                break

            parts.append(block)
            total += len(block)

        return ''.join(parts), index

    def _build_focused_context(self, target_dir: str, suspicious_locations: List[Dict[str, Any]], index: Dict[str, Any]) -> str:
        parts: List[str] = []
        total = 0

        def add_block(rel: str, start: int, end: int):
            nonlocal total
            info = index.get('files', {}).get(rel)
            if not info:
                return
            lines = self._read_file_lines(info['abs'])
            if not lines:
                return
            start = max(1, start)
            end = min(len(lines), end)
            numbered = '\n'.join([f"{i:6d}: {lines[i-1]}" for i in range(start, end + 1)])
            block = f"\n// FILE: {rel} (lines {start}-{end})\n{numbered}\n"

            if total + len(block) > self.max_context_chars:
                remaining = self.max_context_chars - total
                if remaining > 0:
                    parts.append(block[:remaining])
                total = self.max_context_chars
                return

            parts.append(block)
            total += len(block)

        for loc in suspicious_locations:
            rel = loc.get('file')
            lr = loc.get('line_range') or [1, 200]
            if not rel or not isinstance(lr, list) or len(lr) != 2:
                continue
            start, end = lr
            try:
                start_i = int(start)
                end_i = int(end)
            except Exception:
                start_i, end_i = 1, 200

            pad = 120  # Increase padding to capture function bodies
            add_block(rel, start_i - pad, end_i + pad)
            if total >= self.max_context_chars:
                break

        if not parts:
            return ''

        return ''.join(parts)
