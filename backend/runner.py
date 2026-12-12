"""Opt-in local Docker runner. Never falls back to host execution."""
import os, subprocess, tempfile, uuid, time, shutil, threading
from pathlib import Path

LOCK = threading.BoundedSemaphore(1)
IMAGES = {'python':'python:3.12-slim','c':'gcc:14','cpp':'gcc:14'}

def enabled():
    return os.getenv('VERDICT_EXECUTION','0') == '1' and bool(shutil.which('docker'))

def run(code, language, sample, expected):
    if not enabled(): return {'status':'unavailable','detail':'Docker execution is disabled or Docker CLI is missing.'}
    if not code.strip(): return {'status':'skipped','detail':'No reference program supplied.'}
    if not LOCK.acquire(blocking=False): return {'status':'unavailable','detail':'Runner busy; retry later.'}
    name='verdict-'+uuid.uuid4().hex
    start=time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); root.chmod(0o755)
            filename={'python':'main.py','c':'main.c','cpp':'main.cpp'}[language]
            (root/filename).write_text(code,encoding='utf-8'); (root/filename).chmod(0o644)
            (root/'input.txt').write_text(sample+'\n',encoding='utf-8'); (root/'input.txt').chmod(0o644)
            command={'python':'python -I -B /submission/main.py < /submission/input.txt','c':'gcc /submission/main.c -O2 -o /tmp/program || exit 42; /tmp/program < /submission/input.txt','cpp':'g++ /submission/main.cpp -std=c++17 -O2 -o /tmp/program || exit 42; /tmp/program < /submission/input.txt'}[language]
            args=['docker','run','--rm','--name',name,'--pull=never','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--user=65534:65534','--memory=256m','--memory-swap=256m','--cpus=1','--pids-limit=32','--ulimit','nofile=64:64','--ulimit','fsize=65536:65536','--tmpfs','/tmp:rw,exec,nosuid,nodev,size=32m','--mount',f'type=bind,source={root},target=/submission,readonly',IMAGES[language],'/bin/sh','-c',command+' > /tmp/out 2> /tmp/err; rc=$?; head -c 8192 /tmp/out; head -c 2048 /tmp/err >&2; exit $rc']
            # Bound compiler output as well, and avoid unbounded host-side capture.
            args[-1]='('+command+') > /tmp/out 2> /tmp/err; rc=$?; head -c 8192 /tmp/out; head -c 2048 /tmp/err >&2; exit $rc'
            p=subprocess.run(args,capture_output=True,timeout=15)
            out=p.stdout.decode('utf-8','replace'); err=p.stderr.decode('utf-8','replace')
            status='unavailable' if p.returncode==125 else 'compile_error' if p.returncode==42 and language!='python' else 'runtime_error' if p.returncode else 'output_limit' if len(p.stdout)>=8192 else 'passed' if out.split()==expected.split() else 'wrong_answer'
            return {'status':status,'stdout':out,'stderr':err,'expected':expected,'elapsed_ms':round((time.monotonic()-start)*1000),'detail':'Wall time includes container startup and compilation; whitespace-token comparison.'}
    except subprocess.TimeoutExpired: return {'status':'timeout','detail':'15-second wall-clock limit exceeded.'}
    except OSError: return {'status':'unavailable','detail':'Docker could not be started.'}
    finally:
        try: subprocess.run(['docker','rm','-f',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
        except (OSError,subprocess.TimeoutExpired): pass
        LOCK.release()
