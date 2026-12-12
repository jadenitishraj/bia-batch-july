"""Upload the Vite build to Amplify without asking Amplify to rebuild it."""
import json
import subprocess
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path


def output(name):
    return subprocess.check_output(['terraform', '-chdir=terraform', 'output', '-raw', name], text=True).strip()


def aws(*args):
    return json.loads(subprocess.check_output(['aws', 'amplify', *args, '--region', output('region'), '--output', 'json'], text=True))


app = output('frontend_app')
deployment = aws('create-deployment', '--app-id', app, '--branch-name', 'classroom')
with tempfile.TemporaryDirectory() as directory:
    archive = Path(directory) / 'frontend.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for path in Path('frontend/dist').rglob('*'):
            if path.is_file():
                bundle.write(path, path.relative_to('frontend/dist'))
    request = urllib.request.Request(deployment['zipUploadUrl'], data=archive.read_bytes(), method='PUT')
    with urllib.request.urlopen(request, timeout=120):
        pass
aws('start-deployment', '--app-id', app, '--branch-name', 'classroom', '--job-id', deployment['jobId'])
for _ in range(60):
    job = aws('get-job', '--app-id', app, '--branch-name', 'classroom', '--job-id', deployment['jobId'])
    status = job['job']['summary']['status']
    if status == 'SUCCEED':
        print('Frontend published:', output('frontend_url'))
        break
    if status in ('FAILED', 'CANCELLED'):
        raise SystemExit('Amplify deployment did not succeed: ' + status)
    time.sleep(10)
else:
    raise SystemExit('Amplify deployment is still pending; inspect its job in AWS.')
