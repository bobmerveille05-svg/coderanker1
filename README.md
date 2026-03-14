# CodeRanker

CodeRanker is a multi-agent orchestration framework for AI-assisted software development.

## Quick Start

Initialize a workspace:

```bash
python -m coderanker init my-project
```

Check state:

```bash
python -m coderanker status
```

Advance one state-machine step manually:

```bash
python -m coderanker advance
```

## Run Orchestration

Single cycle:

```bash
python -m coderanker run --once --mock-agents
```

Run until terminal stage:

```bash
python -m coderanker run --max-cycles 30 --mock-agents
```

Run with retry tuning:

```bash
python -m coderanker run --once --mock-agents --retry-max-retries 2 --retry-initial-delay 0.1 --retry-factor 2.5 --retry-max-delay 1.5
```

Real provider mode (Ollama):

```bash
python -m coderanker run --once --provider ollama --model llama3 --base-url http://localhost:11434
```

Notes:
- `--mock-agents` avoids network/LLM calls and is useful for local flow validation.
- Without `--mock-agents`, provider bootstrap must succeed (`ollama` currently supported).

## Resume and Recovery

Resume from latest checkpoint:

```bash
python -m coderanker run --resume --once --mock-agents
```

If no checkpoint exists, command exits with a clear error.
If checkpoint is corrupted, command exits with a checkpoint-read error.

Checkpoints are written under:

```text
project_ai/memory/sessions/
```

Structured run logs are written under:

```text
project_ai/logs/run-<id>.jsonl
```

Each run log includes at least:
- `run_once_start`
- `run_once_end`

## Testing

Run all tests:

```bash
python -m pytest tests -q
```

Run core coverage:

```bash
python -m pytest --cov=coderanker.core --cov-report=term-missing -q
```
