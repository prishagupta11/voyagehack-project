API_PY := $(firstword $(wildcard apps/api/.venv/Scripts/python.exe apps/api/.venv/bin/python) python)

.PHONY: dev test lint

dev:
	$(API_PY) -c "import subprocess, sys, time; procs = []; \
	try: \
		procs.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--reload', '--port', '8000'], cwd='apps/api')); \
		procs.append(subprocess.Popen(['npm', 'run', 'dev'], cwd='apps/web', shell=(sys.platform=='win32'))); \
		while all(p.poll() is None for p in procs): time.sleep(0.5); \
		rc = next((p.returncode for p in procs if p.returncode not in (None, 0)), 0); \
		sys.exit(rc); \
	finally: \
		[p.terminate() for p in procs if p.poll() is None]; \
		[p.wait() for p in procs]"

test:
	$(API_PY) -m pytest apps/api/tests
	npm --prefix apps/web test

lint:
	$(API_PY) -m compileall -q apps/api/app apps/api/tests
	npm --prefix apps/web run lint
