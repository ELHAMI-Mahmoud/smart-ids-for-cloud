"""API et console React locales pour les exports Network Watcher."""
import hashlib
import json
from datetime import datetime, timezone
from http.client import HTTPConnection, HTTPException

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, PlainTextResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from smart_ids.anomaly import aggregate
from smart_ids.azure_flow_logs import MAX_BYTES, import_files, normalize_mac
from smart_ids.azure_live import INBOX, read_snapshots
from smart_ids.pipeline import ROOT, detect

DIST = ROOT / 'frontend' / 'dist'


def analyze(files, cidrs, mac):
    batch = import_files(files, cidrs, mac)
    flows = batch.flows
    counts = batch.diagnostics.groupby(['status', 'reason']).size().reset_index(name='count')
    alerts, windows, observations = [], [], []
    if not flows.empty:
        columns = ['timestamp', 'src_ip', 'dst_ip', 'dst_port', 'protocol', 'direction', 'bytes']
        latest_flows = flows.sort_values('timestamp', ascending=False, kind='stable').head(200)
        observations = json.loads(latest_flows[columns].to_json(orient='records', date_format='iso'))
        windows = json.loads(aggregate(flows).to_json(orient='records', date_format='iso'))
        alerts = json.loads(detect(flows).to_json(orient='records', date_format='iso'))
    for alert in alerts:
        # Identité stable pour la mise à jour d'une alerte si le compteur évolue.
        identity = [normalize_mac(mac), sorted(set(cidrs)), alert['window'], alert['rule'],
                    alert['src_ip'], alert['dst_ip']]
        alert['id'] = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    return dict(alerts=alerts, windows=windows, observations=observations, diagnostics=counts.to_dict('records'),
                files=len(files), retained=len(flows),
                latest=None if flows.empty else flows.timestamp.max().isoformat(),
                checked=datetime.now(timezone.utc).isoformat())


async def logs(request: Request):
    cidrs = request.query_params.get('cidrs', '').split()
    mac = request.query_params.get('mac', '')
    issues = []
    try:
        if request.method == 'POST':
            data = bytearray()
            async for chunk in request.stream():
                if len(data) + len(chunk) > MAX_BYTES:
                    return JSONResponse({'error': 'Limite de 20 Mio dépassée.'}, status_code=413)
                data.extend(chunk)
            files = [('import.json', bytes(data))]
        else:
            files, failures, omitted = await run_in_threadpool(read_snapshots, INBOX)
            if failures or omitted:
                issues.append(f'{len(failures)} fichiers inaccessibles, {omitted} plus anciens exclus.')
        result = await run_in_threadpool(analyze, files, cidrs, mac)
    except ValueError as exc:
        return JSONResponse({'error': str(exc)}, status_code=400)
    return JSONResponse({**result, 'issues': issues}, headers={'Cache-Control': 'no-store'})


async def console(request):
    index = DIST / 'index.html'
    if not index.is_file():
        return PlainTextResponse('Compiler la console avec npm run build dans frontend/.', status_code=503)
    return FileResponse(index)


app = Starlette(routes=[
    Route('/api/azure/import', logs, methods=['POST']),
    Route('/api/azure/live', logs),
    Mount('/assets', StaticFiles(directory=DIST / 'assets', check_dir=False)),
    Route('/{page:path}', console),
])

def console_running(port):
    """Reconnaître aussi les versions déjà lancées, sans lire de journal local."""
    connection = HTTPConnection('127.0.0.1', port, timeout=2)
    try:
        connection.request('POST', '/api/azure/import', body=b'')
        response = connection.getresponse()
        return (response.status == 400
                and response.headers.get_content_type() == 'application/json'
                and json.loads(response.read(2048)) == {
                    'error': 'Définir les CIDR explicites des hôtes du laboratoire.'})
    except (OSError, HTTPException, ValueError):
        return False
    finally:
        connection.close()


if __name__ == '__main__':
    import uvicorn
    port = 8765
    if console_running(port):
        print(f'Smart IDS fonctionne déjà. Ouvrez http://127.0.0.1:{port}/azure')
    else:
        uvicorn.run(app, host='127.0.0.1', port=port)
