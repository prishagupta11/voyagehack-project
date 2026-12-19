API_PY := $(firstword $(wildcard apps/api/.venv/Scripts/python.exe apps/api/.venv/bin/python) python)

.PHONY: dev test lint evals demo-seed verify-live

dev:
	$(API_PY) -c "import subprocess, sys, time; \
	procs = [subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--reload', '--port', '8000'], cwd='apps/api'), subprocess.Popen(['npm', 'run', 'dev'], cwd='apps/web', shell=(sys.platform=='win32'))]; \
	[time.sleep(0.5) for _ in iter(lambda: all(p.poll() is None for p in procs), False)]; \
	rc = next((p.returncode for p in procs if p.returncode not in (None, 0)), 0); \
	[p.terminate() for p in procs if p.poll() is None]; \
	[p.wait() for p in procs]; \
	sys.exit(rc)"

test:
	$(API_PY) -m pytest apps/api/tests
	npm --prefix apps/web test

lint:
	$(API_PY) -m compileall -q apps/api/app apps/api/tests apps/api/evals apps/api/scripts
	npm --prefix apps/web run lint

evals:
	$(API_PY) apps/api/evals/run_evals.py

demo-seed:
	$(API_PY) apps/api/scripts/demo_seed.py

verify-live:
	$(API_PY) scripts/verify_live.py
