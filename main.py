#!/usr/bin/env python3
import argparse
import sys
import os
import json
import time
from typing import Any, Dict, List, Tuple

from llm_wrapper import LLMClient
from strategies.baseline import BaselineStrategy
from strategies.pattern_based import PatternBasedStrategy
from strategies.callgraph import CallGraphStrategy
from strategies.custom_strategy import CustomStrategy
from pipeline.orchestrator import PipelineOrchestrator
from patch_generator import PatchGenerator


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def write_json(path: str, data: Any) -> None:
    ensure_dir(os.path.dirname(path))
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def write_text(path: str, text: str) -> None:
    ensure_dir(os.path.dirname(path))
    with open(path, 'w', encoding='utf-8', errors='ignore') as f:
        f.write(text)


def read_text(path: str) -> str:
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()


def summarize_vulnerabilities(vulns: List[Dict[str, Any]]) -> str:
    if not vulns:
        return 'No vulnerabilities reported.\n'
    lines: List[str] = []
    for v in vulns:
        cwe = v.get('cwe_type') or v.get('cwe') or 'UNKNOWN'
        sev = v.get('severity') or 'UNKNOWN'
        loc = v.get('location') or {}
        file = loc.get('file') or v.get('file') or 'UNKNOWN'
        line = loc.get('line') or v.get('line') or 'UNKNOWN'
        desc = (v.get('description') or '').strip().replace('\n', ' ')
        if len(desc) > 200:
            desc = desc[:200] + '...'
        lines.append(f"- {cwe} {sev} {file}:{line} {desc}")
    return "\n".join(lines) + "\n"


def get_c_cpp_files(target_dir: str) -> List[str]:
    exts = ('.c', '.cc', '.cpp', '.cxx', '.h', '.hpp')
    out: List[str] = []
    for root, _, files in os.walk(target_dir):
        for fn in files:
            if fn.lower().endswith(exts):
                out.append(os.path.join(root, fn))
    return sorted(out)


def read_code_from_directory(target_dir: str, max_chars: int = 120_000) -> str:
    parts: List[str] = []
    total = 0
    for fp in get_c_cpp_files(target_dir):
        rel = os.path.relpath(fp, target_dir)
        try:
            with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.read().splitlines()
        except Exception:
            continue

        numbered = '\n'.join([f"{i:6d}: {line}" for i, line in enumerate(lines, start=1)])
        block = f"\n// FILE: {rel}\n{numbered}\n"
        if total + len(block) > max_chars:
            remaining = max_chars - total
            if remaining > 0:
                parts.append(block[:remaining])
            break
        parts.append(block)
        total += len(block)
    return ''.join(parts)


def list_sample_dirs(root: str, recursive: bool = False) -> List[str]:
    out: List[str] = []
    if recursive:
        # For real-world projects: include all subdirectories recursively
        for root_dir, dirs, _ in os.walk(root):
            for d in dirs:
                out.append(os.path.join(root_dir, d))
    else:
        # For structured sample datasets: only immediate subdirectories
        for entry in os.scandir(root):
            if entry.is_dir():
                out.append(entry.path)
    return sorted(out)


def run_strategies_mode(target_dir: str, args):
    """Part 1: Strategy Evaluation"""
    print(f"Running strategies on: {target_dir}")

    llm_client = LLMClient(
        api_key=args.api_key,
        model=args.model,
        api_url=args.api_url,
        provider=args.provider,
        debug=getattr(args, 'debug', False),
    )

    strategies = [
        BaselineStrategy(llm_client),
        PatternBasedStrategy(llm_client),
        CallGraphStrategy(llm_client),
        CustomStrategy(llm_client),
    ]

    all_results: Dict[str, Any] = {'strategies': {}}
    for strategy in strategies:
        print(f"Running {strategy.name}...")
        start = time.time()
        res = strategy.analyze(target_dir)
        duration = time.time() - start
        all_results['strategies'][strategy.name] = {
            'duration_sec': duration,
            'result': res,
        }
        model_suffix = f"_{args.model}" if getattr(args, 'append_model', False) else ""
        out_path = os.path.join('results', f'strategies_{strategy.name}{model_suffix}.json')
        write_json(out_path, res)
        print(f"Saved: {out_path}")

    # Generate human-readable summary
    txt_lines: List[str] = [f"Strategies evaluation on: {target_dir}", ""]
    for name, data in all_results['strategies'].items():
        txt_lines.append(f"{name}: {data['duration_sec']:.2f}s, {len(data['result'].get('vulnerabilities', []))} findings")
    model_suffix = f"_{args.model}" if getattr(args, 'append_model', False) else ""
    write_text(os.path.join('results', f'strategies_results{model_suffix}.txt'), "\n".join(txt_lines))


def run_patch_mode(target_dir: str, args):
    """Part 3: Patch Generation & Validation"""
    print(f"Generating patches for: {target_dir}")

    generation_model = args.model
    if generation_model == 'VulnLLM-R-7B':
        raise ValueError('For patch generation, choose a model other than VulnLLM-R-7B (e.g., DeepSeek-V3.1).')

    verify_model = args.verify_model
    if args.provider == 'openrouter' and not verify_model:
        verify_model = generation_model
    if not verify_model:
        verify_model = 'VulnLLM-R-7B'

    llm_client = LLMClient(
        api_key=args.api_key,
        model=generation_model,
        api_url=args.api_url,
        provider=args.provider,
        debug=getattr(args, 'debug', False),
    )
    generator = PatchGenerator(llm_client=llm_client, generation_model=generation_model, verification_model=verify_model)

    os.makedirs('patches', exist_ok=True)
    patched_items: List[Dict[str, Any]] = []

    sample_dirs = list_sample_dirs(target_dir, recursive=True)
    vulnerable_sample_dirs = [d for d in sample_dirs if any(os.path.basename(d).endswith(s) for s in ('vulnerable',))]
    targets = vulnerable_sample_dirs if vulnerable_sample_dirs else [target_dir]

    for tdir in targets:
        files = get_c_cpp_files(tdir)
        if not files:
            continue

        for fp in files:
            start = time.time()
            try:
                dataset_out_path = None
                # Force LLM generation: ignore existing patched files in test_samples/*-patched/
                # if vulnerable_sample_dirs:
                #     base_dir = os.path.basename(os.path.abspath(tdir))
                #     if any(base_dir.endswith(s) for s in ('vulnerable',)):
                #         # strip the last suffix and replace with 'patched'
                #         patched_dir = base_dir
                #         for s in ('vulnerable',):
                #             if patched_dir.endswith(s):
                #                 patched_dir = patched_dir[:-len(s)] + 'patched'
                #                 break
                #         dataset_rel = os.path.relpath(fp, tdir)
                #         dataset_out_path = os.path.join(os.path.dirname(os.path.abspath(tdir)), patched_dir, dataset_rel)
                #         if os.path.exists(dataset_out_path):
                #             existing_patched_code = read_text(dataset_out_path)

                #             if vulnerable_sample_dirs:
                #                 rel = os.path.relpath(fp, target_dir)
                #             else:
                #                 rel = os.path.relpath(fp, tdir)

                #             out_path = os.path.join('patches', rel)
                #             generator.save_patch(existing_patched_code, out_path)

                #             base_name = os.path.basename(fp)
                #             stem, ext = os.path.splitext(base_name)
                #             if stem.lower().startswith('sample') and any(ch.isdigit() for ch in stem):
                #                 flat_name = f"{stem}_patched{ext}"
                #             else:
                #                 safe_rel = rel.replace('\\', '__').replace('/', '__')
                #                 safe_stem, safe_ext = os.path.splitext(safe_rel)
                #                 flat_name = f"{safe_stem}_patched{safe_ext}"
                #             flat_out_path = os.path.join('patches', flat_name)
                #             if not os.path.exists(flat_out_path):
                #                 generator.save_patch(existing_patched_code, flat_out_path)

                #             patched_items.append({
                #                 'input_file': fp,
                #                 'output_file': out_path,
                #                 'flat_output_file': flat_out_path,
                #                 'dataset_output_file': dataset_out_path,
                #                 'skipped_generation': True,
                #                 'reason': 'Dataset patched file already existed; copied to patches outputs without re-calling LLM.',
                #                 'execution_time_sec': time.time() - start,
                #             })
                #             continue

                gen = generator.generate_patch(fp)
                val = generator.validate_patch(gen.get('patched_code', ''))
            except Exception as e:
                patched_items.append({
                    'input_file': fp,
                    'error': str(e),
                    'execution_time_sec': time.time() - start,
                })
                continue

            if vulnerable_sample_dirs:
                rel = os.path.relpath(fp, target_dir)
            else:
                rel = os.path.relpath(fp, tdir)

            out_path = os.path.join('patches', rel)
            out_dir = os.path.dirname(out_path)
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
            generator.save_patch(gen.get('patched_code', ''), out_path)

            base_name = os.path.basename(fp)
            stem, ext = os.path.splitext(base_name)
            if stem.lower().startswith('sample') and any(ch.isdigit() for ch in stem):
                flat_name = f"{stem}_patched{ext}"
            else:
                safe_rel = rel.replace('\\', '__').replace('/', '__')
                safe_stem, safe_ext = os.path.splitext(safe_rel)
                flat_name = f"{safe_stem}_patched{safe_ext}"
            flat_out_path = os.path.join('patches', flat_name)
            if not os.path.exists(flat_out_path):
                generator.save_patch(gen.get('patched_code', ''), flat_out_path)

            if dataset_out_path is not None:
                generator.save_patch(gen.get('patched_code', ''), dataset_out_path)

            item = {
                'input_file': fp,
                'output_file': out_path,
                'flat_output_file': flat_out_path,
                'dataset_output_file': dataset_out_path,
                'generation': gen,
                'validation': val,
                'execution_time_sec': time.time() - start,
            }
            patched_items.append(item)
            print(f"Patched: {rel} -> {out_path}")

    if not patched_items:
        print('No C/C++ files found to patch under target.')
        return

    write_json(os.path.join('results', 'patch_results.json'), {'patches': patched_items})


def run_compare_mode(target_dir: str, args):
    """Part 4: LLM Model Comparison"""
    print(f"Comparing models on: {target_dir}")

    if args.provider == 'openrouter':
        models = [args.model]
    else:
        models = ['VulnLLM-R-7B', 'DeepSeek-V3.1', 'GPT-OSS-120B', 'Qwen3-32B']

    # Load existing results if any
    out_path = os.path.join('results', 'comparison_results.json')
    temp_path = os.path.join('results', 'comparison_results_partial.json')
    all_results: Dict[str, Any] = {'models': {}}
    if os.path.exists(temp_path):
        all_results = read_json(temp_path)
        print(f"Loaded existing partial results from {temp_path}")
    elif os.path.exists(out_path):
        # If final file exists, treat as complete and skip all
        print(f"Final results already exist at {out_path}. Nothing to do.")
        return

    sample_dirs = [
        d for d in list_sample_dirs(target_dir)
        if any(os.path.basename(d).endswith(s) for s in ('vulnerable', 'patched'))
    ]
    unlabeled_mode = False
    if not sample_dirs:
        # General/unseen dataset mode: treat each immediate subdirectory as an independent target.
        # If the target has no subdirectories, analyze the target directory itself.
        unlabeled_mode = True
        sample_dirs = list_sample_dirs(target_dir, recursive=True)
        if not sample_dirs:
            sample_dirs = [target_dir]

    for model in models:
        if model in all_results.get('models', {}):
            print(f"Skipping {model}: already completed.")
            continue

        print(f"Running model: {model}")
        llm_client = LLMClient(
            api_key=args.api_key,
            model=model,
            api_url=args.api_url,
            provider=args.provider,
            debug=getattr(args, 'debug', False),
        )
        strategy = PatternBasedStrategy(llm_client)

        tp = tn = fp = fn = 0
        per_sample: List[Dict[str, Any]] = []

        for sd in sample_dirs:
            label = None
            base = os.path.basename(sd)
            if not unlabeled_mode:
                if any(base.endswith(s) for s in ('vulnerable',)):
                    label = 'VULNERABLE'
                elif any(base.endswith(s) for s in ('patched',)):
                    label = 'SAFE'

            start = time.time()
            res = strategy.analyze(sd)
            duration = time.time() - start
            pred = 'VULNERABLE' if res.get('vulnerabilities') else 'SAFE'

            if not unlabeled_mode:
                if label == 'VULNERABLE' and pred == 'VULNERABLE':
                    tp += 1
                elif label == 'SAFE' and pred == 'SAFE':
                    tn += 1
                elif label == 'SAFE' and pred == 'VULNERABLE':
                    fp += 1
                elif label == 'VULNERABLE' and pred == 'SAFE':
                    fn += 1

            per_sample.append({
                'sample_dir': sd,
                'label': label,
                'prediction': pred,
                'execution_time_sec': duration,
                'vulnerabilities': res.get('vulnerabilities', []),
            })

        if unlabeled_mode:
            precision = recall = f1 = None
        else:
            precision = tp / (tp + fp) if (tp + fp) else 0.0
            recall = tp / (tp + fn) if (tp + fn) else 0.0
            f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) else 0.0

        all_results['models'][model] = {
            'unlabeled_mode': unlabeled_mode,
            'tp': tp,
            'tn': tn,
            'fp': fp,
            'fn': fn,
            'precision': precision,
            'recall': recall,
            'f1': f1,
            'per_sample': per_sample,
        }
        # Save after each model completes to a temporary file
        write_json(temp_path, all_results)
        print(f"Saved partial results for {model} to {temp_path}")

        if unlabeled_mode:
            print(f"Model {model}: unlabeled dataset mode (no TP/TN/FP/FN computed)")
        else:
            print(f"Model {model}: TP={tp} TN={tn} FP={fp} FN={fn} F1={f1:.3f}")

    # Write final combined results and clean up temp file
    write_json(out_path, all_results)
    if os.path.exists(temp_path):
        os.remove(temp_path)
        print(f"Removed temporary file: {temp_path}")
    print(f"Saved final results to {out_path}")

    txt_lines: List[str] = [f"Dataset: {target_dir}", ""]
    for model, mres in all_results.get('models', {}).items():
        txt_lines.append(f"Model: {model}")
        if mres.get('unlabeled_mode'):
            txt_lines.append("Unlabeled dataset mode: no vulnerable/patched ground-truth detected; metrics not computed.")
        else:
            txt_lines.append(f"TP={mres.get('tp')} TN={mres.get('tn')} FP={mres.get('fp')} FN={mres.get('fn')}")
            txt_lines.append(
                f"Precision={mres.get('precision')} Recall={mres.get('recall')} F1={mres.get('f1')}"
            )
        txt_lines.append("")
    write_text(os.path.join('results', 'comparison_results.txt'), "\n".join(txt_lines))


def run_pipeline_mode(target_dir: str, args):
    """Part 2: Multi-Stage Analysis Pipeline"""
    print(f"Running pipeline on: {target_dir}")

    llm_client = LLMClient(
        api_key=args.api_key,
        model=args.model,
        api_url=args.api_url,
        provider=args.provider,
        debug=getattr(args, 'debug', False),
    )
    pipeline = PipelineOrchestrator(llm_client)

    start = time.time()
    res = pipeline.run(target_dir)
    duration = time.time() - start

    target_name = os.path.basename(os.path.abspath(target_dir))
    model_suffix = f"_{args.model}" if getattr(args, 'append_model', False) else ""
    out_path = os.path.join('results', f'pipeline_{target_name}{model_suffix}.json')
    write_json(out_path, res)
    print(f"Saved: {out_path}")

    # Generate human-readable summary
    txt_lines: List[str] = [f"Pipeline analysis on: {target_dir}", ""]
    txt_lines.append(f"Duration: {duration:.2f}s")
    txt_lines.append(f"Final vulnerabilities: {len(res.get('final_vulnerabilities', []))}")
    for v in res.get('final_vulnerabilities', []):
        txt_lines.append(f"- {v.get('cwe_type')} ({v.get('severity')}): {v.get('description')} @ {v.get('location', {}).get('file')}:{v.get('location', {}).get('line')}")
    write_text(os.path.join('results', f'pipeline_{target_name}{model_suffix}.txt'), "\n".join(txt_lines))


def run_realworld_mode(target_dir: str, args):
    """Part 5: Real-World Analysis"""
    print(f"Analyzing real-world project: {target_dir}")

    llm_client = LLMClient(
        api_key=args.api_key,
        model=args.model,
        api_url=args.api_url,
        provider=args.provider,
        debug=getattr(args, 'debug', False),
    )
    strategy = CustomStrategy(llm_client)

    start = time.time()
    res = strategy.analyze(target_dir)
    duration = time.time() - start

    target_name = os.path.basename(os.path.abspath(target_dir))
    model_suffix = f"_{args.model}" if getattr(args, 'append_model', False) else ""
    out_path = os.path.join('results', f'realworld_{target_name}{model_suffix}.json')
    write_json(out_path, res)
    print(f"Saved: {out_path}")

    # Generate human-readable summary
    txt_lines: List[str] = [f"Real-world analysis on: {target_dir}", ""]
    txt_lines.append(f"Strategy: {res.get('strategy')}")
    txt_lines.append(f"Duration: {duration:.2f}s")
    txt_lines.append(f"Vulnerabilities found: {len(res.get('vulnerabilities', []))}")
    for v in res.get('vulnerabilities', []):
        txt_lines.append(f"- {v.get('cwe_type')} ({v.get('severity')}): {v.get('description')} @ {v.get('location', {}).get('file')}:{v.get('location', {}).get('line')}")
    write_text(os.path.join('results', f'realworld_{target_name}{model_suffix}.txt'), "\n".join(txt_lines))


def main():
    parser = argparse.ArgumentParser(description='HW3: LLM-Based Vulnerability Detection')

    parser.add_argument('--mode', required=True,
                       choices=['strategies', 'pipeline', 'patch', 'compare', 'realworld'],
                       help='Assignment part to run')
    parser.add_argument('--target', required=True, help='Target directory')
    parser.add_argument('--api-key', help='API key (or use API_TOKEN env var)')
    parser.add_argument('--api-url', help='API URL (or use API_URL env var)')
    parser.add_argument('--provider', default='course', choices=['course', 'openrouter'],
                       help='LLM provider')
    parser.add_argument('--model', default='VulnLLM-R-7B',
                       help='Model name (default: VulnLLM-R-7B)')
    parser.add_argument('--append-model', action='store_true', default=True,
                       help='Append model name to result filenames to avoid overwrites (default: enabled)')
    parser.add_argument('--debug', action='store_true',
                       help='Enable debug logging for LLM requests')
    parser.add_argument('--verify-model', help='Validation model for patch mode (second model). For OpenRouter, default is the same as --model.')

    args = parser.parse_args()

    if not os.path.exists(args.target):
        print(f"Error: Target not found: {args.target}")
        sys.exit(1)

    handlers = {
        'strategies': run_strategies_mode,
        'pipeline': run_pipeline_mode,
        'patch': run_patch_mode,
        'compare': run_compare_mode,
        'realworld': run_realworld_mode
    }

    handlers[args.mode](args.target, args)


if __name__ == '__main__':
    main()
