.PHONY: help setup validate evaluate eval-graded test assets docker clean

help:           ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*##"};{printf "  %-12s %s\n",$$1,$$2}'

setup:          ## Env check + regenerate assets + smoke test
	python scripts/setup.py

assets:         ## Regenerate asset schemas + manifest from the live registry
	python scripts/generate_assets.py

validate:       ## Config + tool contracts + citation integrity + asset sync + references
	python scripts/validate.py

evaluate:       ## Run the 5 tactical scenarios + write a markdown report
	python scripts/evaluate.py --report evaluation-report.md

eval-graded:    ## Run the model-graded rubric evaluation (heuristic fallback without an LLM key)
	python scripts/eval_model_graded.py --report model-graded-report.md

docker:         ## Build the production container image
	docker build -t volleyball-strategy-advisor:latest .

test:           ## Run the full test suite
	python -m pytest tests/ -q

clean:          ## Remove caches and generated reports
	@rm -rf .pytest_cache .hypothesis .logs */__pycache__ __pycache__ evaluation-report.md model-graded-report.md