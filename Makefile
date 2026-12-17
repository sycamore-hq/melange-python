.PHONY: test test-upstream test-upstream-smoke check-no-js check-no-recursion-limit crosscheck-native update-baseline check-doc-links

# setup-dev.sh creates .venv when the system Python cannot install pytest.
ifneq ($(wildcard .venv/bin/python),)
PYTHON := .venv/bin/python
else
PYTHON := python3
endif

# Project tests, outside the vendored compiler sources.
test:
	$(PYTHON) scripts/check-no-recursion-limit.py
	$(PYTHON) scripts/check-stdlib-status.py
	dune build @stdlib-py/cmi @runtest
	$(PYTHON) scripts/runtime_prims.py --check
	$(PYTHON) -m pytest -q runtime/python/tests scripts/tests

# Full pinned upstream JavaScript blackbox suite, locally and in CI.
test-upstream:
	scripts/test-upstream.sh

# Fast local JavaScript-target smoke check.
test-upstream-smoke:
	scripts/js-smoke.sh

check-no-js:
	scripts/check-no-js.sh

# Shared semantics against the pinned native OCaml toolchain.
crosscheck-native:
	./scripts/crosscheck-native.sh

check-no-recursion-limit:
	$(PYTHON) scripts/check-no-recursion-limit.py

# Reuse recorded results, or collect a full run before merging new passes.
update-baseline:
	@test -f _build/melange-suite/results.json || $(PYTHON) scripts/run_melange_suite.py
	$(PYTHON) scripts/check_melange_baseline.py --results _build/melange-suite/results.json --update

# Validate local Markdown files and GitHub heading fragments.
check-doc-links:
	$(PYTHON) scripts/check_doc_links.py
