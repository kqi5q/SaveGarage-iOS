"""Read-only Smart Outfit work with idempotent starts and short status requests.

A dropped WebKit/LiveContainer connection must not discard the generated result.
No worker changes a save, a draft, a slot, or the main patch job.
"""
import hashlib
import json
import re
import threading
import time

import featurelib as F

_ACTIONS = {'generate', 'inspect', 'search'}
_ID = re.compile(r'[0-9a-f]{32}')
_LOCK = threading.Lock()
_JOBS = {}
_TTL = 300
_MAX = 8


def _prune(now):
    for key, job in list(_JOBS.items()):
        if job['status'] != 'pending' and now - job['finished'] > _TTL:
            del _JOBS[key]
    done = sorted((j['finished'], k) for k, j in _JOBS.items() if j['status'] != 'pending')
    while len(_JOBS) >= _MAX and done:
        _, key = done.pop(0)
        del _JOBS[key]


def _public(job):
    out = {'status': job['status']}
    if job['status'] == 'done':
        out['result'] = job['result']
    return out


def start(request, selection, save_bytes, xbox=False):
    if not isinstance(request, dict) or not _ID.fullmatch(str(request.get('requestId', ''))) or request.get('action') not in _ACTIONS:
        raise F.FeatureError('bad_request', 'invalid Smart Outfit request')
    if request.get('selectionId') != selection or not selection:
        raise F.FeatureError('selection_changed')
    action = request['action']
    params = {k: v for k, v in request.items() if k not in ('requestId', 'action')}
    encoded = json.dumps(params, sort_keys=True, separators=(',', ':')).encode()
    if len(encoded) > 32768:
        raise F.FeatureError('bad_request', 'Smart Outfit request too large')
    signature = hashlib.sha256(action.encode() + b'\0' + encoded).hexdigest()
    key = (selection, request['requestId'])
    with _LOCK:
        _prune(time.monotonic())
        if key in _JOBS:
            job = _JOBS[key]
            if job['signature'] != signature:
                raise F.FeatureError('bad_request', 'request ID already used')
            return _public(job)
        if any(j['status'] == 'pending' for j in _JOBS.values()):
            return {'status': 'busy'}
        job = {'status': 'pending', 'signature': signature, 'finished': 0, 'result': None}
        _JOBS[key] = job

    def work():
        try:
            import smartoutfit as S
            who, slot = params.get('who'), params.get('slot')
            if action == 'generate':
                result = S.generate(save_bytes, who, params.get('prompt', ''), params.get('level', 'Extreme'),
                    params.get('density', 100), slot, params.get('locked', []), params.get('imageColor', ''),
                    params.get('seed', 0), xbox=xbox, replace_id=params.get('replaceId'))
            elif action == 'inspect':
                result = S.inspect(save_bytes, who, slot, params.get('target'), params.get('allowUntested', False), xbox=xbox)
            else:
                result = S.search(save_bytes, who, params.get('query', ''), params.get('rareOnly', False),
                    params.get('level', 'Extreme'), slot, xbox=xbox)
        except F.FeatureError as exc:
            result = {'refused': str(exc), 'detail': getattr(exc, 'detail', None)}
        except Exception as exc:
            # Never print prompts or save data. The class identifies the failure.
            print('SAVEGARAGE_SMART_OUTFIT_ERROR: ' + type(exc).__name__, flush=True)
            result = {'refused': 'outfit_generation_failed', 'detail': type(exc).__name__}
        with _LOCK:
            job.update(status='done', finished=time.monotonic(), result=result)

    threading.Thread(target=work, name='smart-outfit-read', daemon=True).start()
    return {'status': 'pending'}


def status(selection, request_id):
    if not selection or not _ID.fullmatch(str(request_id)):
        raise F.FeatureError('bad_request')
    with _LOCK:
        _prune(time.monotonic())
        job = _JOBS.get((selection, request_id))
        return _public(job) if job else {'status': 'missing'}
