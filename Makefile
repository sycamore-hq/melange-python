.PHONY: test test-upstream check-no-js

# setup-dev.sh creates .venv when the system Python cannot install pytest.
ifneq ($(wildcard .venv/bin/python),)
PYTHON := .venv/bin/python
else
PYTHON := python3
endif

# Project tests, outside the vendored compiler sources.
test:
	dune build @runtest
	$(PYTHON) -m pytest -q runtime/python/tests scripts/tests

# JavaScript-target smoke check; full upstream suite execution follows in NAT-845.
test-upstream:
	scripts/js-smoke.sh

check-no-js:
	scripts/check-no-js.sh
