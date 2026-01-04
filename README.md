# HW3: LLM-Based Vulnerability Detection

## Setup Instructions

```bash
pip install -r requirements.txt
export API_TOKEN="your_course_api_token"
export API_URL="https://llmgw.s4lab.ir"
```

### OpenRouter (for development/testing)

Set an OpenRouter key and run with `--provider openrouter`.

```bash
export OPENROUTER_API_KEY="your_openrouter_key"
```

## Deployment / Installation Steps

1. Install Python 3.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Configure the LLM provider:
- Course API: set `API_TOKEN` (and optionally `API_URL`).
- OpenRouter (development/testing): set `OPENROUTER_API_KEY`.

4. Run any mode from the project root:

```bash
python main.py --mode <MODE> --target <DIR>
```

## Testing Instructions

Run each part of the project using the corresponding `--mode` value. For quick testing, you can run the commands below and confirm that output files appear under `results/` and `patches/`.

## Example Commands

```bash
# Part 1: Test strategies on provided samples
python main.py --mode strategies --target provided_samples/ --provider course --model VulnLLM-R-7B

# Part 2: Run multi-stage pipeline
python main.py --mode pipeline --target provided_samples/ --provider course --model VulnLLM-R-7B

# Part 3: Generate patches
python main.py --mode patch --target provided_samples/ --provider course --model DeepSeek-V3.1 --verify-model VulnLLM-R-7B

# Part 4: Compare required models on evaluation dataset
python main.py --mode compare --target test_samples/ --provider course

# Part 5: Analyze a real-world project
python main.py --mode realworld --target ./realworld/tinyxml2 --provider course --model VulnLLM-R-7B
```

### Usage with OpenRouter

```bash
# Part 1: Strategies
python main.py --mode strategies --target provided_samples/ --provider openrouter --model deepseek/deepseek-v3.2

# Part 2: Pipeline
python main.py --mode pipeline --target provided_samples/ --provider openrouter --model deepseek/deepseek-v3.2

# Part 3: Patch generation
python main.py --mode patch --target test_samples/ --provider openrouter --model deepseek/deepseek-v3.2

# Part 4: Model comparison
python main.py --mode compare --target test_samples/ --provider openrouter --model deepseek/deepseek-v3.2

# Part 5: Real-world analysis
python main.py --mode realworld --target ./realworld/tinyxml2 --provider openrouter --model deepseek/deepseek-v3.2
```

## Directory Structure

```
submission/
├── main.py
├── llm_wrapper.py
├── utils.py
├── strategies/
│   ├── baseline.py
│   ├── pattern_based.py
│   ├── callgraph.py
│   └── custom_strategy.py
├── pipeline/
│   ├── stage1_triage.py
│   ├── stage2_analysis.py
│   ├── stage3_verify.py
│   └── orchestrator.py
├── patch_generator.py
├── patches/
├── results/
├── provided_samples/
├── test_samples/
├── realworld/
└── report.pdf
```

## Output files

- Strategy runs write `results/strategies_<StrategyName>_<Model>.json` and `results/strategies_results.txt`
- Pipeline runs write `results/pipeline_<target_dir_name>_<Model>.json` and `results/pipeline_results.txt`
- Patch runs write `results/patch_results.json` and patches under `patches/`
- Compare mode writes `results/comparison_results.json` and `results/comparison_results.txt`
- Real-world runs write `results/realworld_<target_dir_name>.json` and `results/realworld_results.txt`
