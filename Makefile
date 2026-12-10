.PHONY: setup install run check lint sast test migrate backup restore verify mutation
PYTHON := .venv/bin/python
setup install:
	bash lab3/scripts/setup.sh
run:
	$(PYTHON) run.py
migrate:
	$(PYTHON) -m lab3.scripts.migrate
	$(PYTHON) -m scripts.bootstrap_admin
backup:
	$(PYTHON) -m lab3.scripts.backup create "$(FILE)"
restore:
	$(PYTHON) -m lab3.scripts.backup restore "$(FILE)"
lint:
	$(PYTHON) -m ruff check app tests scripts lab2/scripts lab3 run.py
	$(PYTHON) -m ruff format --check app tests scripts lab2/scripts lab3 run.py
sast:
	mkdir -p lab3/reports
	$(PYTHON) -m bandit -r app scripts lab3/scripts lab3/migrations -f json -o lab3/reports/bandit.json
check:
	node --check app/static/app.js
	bash -n lab3/scripts/setup.sh
	@for script in scripts/*.sh lab2/scripts/*.sh; do bash -n "$$script" || exit 1; done
	git diff --check
	$(PYTHON) scripts/check_repository.py
	$(PYTHON) -m lab3.scripts.policy
test:
	$(PYTHON) -m lab3.scripts.test
mutation:
	$(PYTHON) -m lab3.scripts.mutation
verify:
	$(MAKE) lint
	$(MAKE) sast
	$(MAKE) check
	$(MAKE) test
	$(MAKE) mutation
