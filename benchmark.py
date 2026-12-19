"""Print a JSON plan by default. --live spends subscription requests."""
import argparse
from collections import Counter
import json
import re
import secrets
import subprocess
import time

import transport

TOOL = {'type': 'function', 'function': {
    'name': 'sample', 'description': 'Return a fresh synthetic token.',
    'parameters': {'type': 'object', 'properties': {}, 'additionalProperties': False}}}


def catalog():
    proc = transport.invoke(['models'], b'', 10)
    if proc.returncode:
        return []
    ids = re.findall(r'(?m)^[ \t]*(pplx_[a-z0-9_]{1,100})[ \t]{2,}\S',
                     proc.stdout.decode('utf-8', 'replace'))
    return list(dict.fromkeys(ids))


def probe(ask, kind):
    expected = 'READY'
    tools = [TOOL] if kind == 'tool' else None
    prompt = ('Call sample once with no arguments. Once you receive its result, reply '
              'with only the exact token returned.' if tools else 'Reply with only READY.')
    messages = [dict(role='user', content=prompt)]
    choice = ask(messages, tools)
    if tools:
        msg = choice['message']
        calls = msg.get('tool_calls')
        if not calls:
            return 'missing_call'
        if (choice['finish_reason'] != 'tool_calls' or msg['role'] != 'assistant'
                or msg.get('content') or not isinstance(calls, list) or len(calls) != 1):
            return 'invalid_call'
        call = calls[0]
        fn = call['function']
        if (call['type'] != 'function' or not isinstance(call['id'], str) or not call['id']
                or fn['name'] != 'sample' or json.loads(fn['arguments']) != {}):
            return 'invalid_call'
        expected = secrets.token_hex(12)
        result = dict(role='tool', tool_call_id=call['id'], content=expected)
        choice = ask([*messages, msg, result], tools)
    msg = choice['message']
    if msg.get('tool_calls'):
        return 'unexpected_call'
    if choice['finish_reason'] != 'stop' or msg['role'] != 'assistant':
        return 'invalid_response'
    if msg['content'].strip() != expected:
        return 'wrong_result' if tools else 'wrong_text'
    return None


def measure(ask, kind, trials):
    failures = Counter()
    start = time.perf_counter()
    for _ in range(trials):
        try:
            error = probe(ask, kind)
        except (TimeoutError, subprocess.TimeoutExpired):
            error = 'timeout'
        except transport.TransportError as exc:
            error = {'Perplexity timed out': 'timeout', 'Perplexity busy': 'busy',
                     'Invalid host tool response': 'invalid_call',
                     'Invalid Perplexity output': 'invalid_response'}.get(str(exc), 'transport')
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            error = 'invalid_response'
        except Exception:
            error = 'internal'
        if error:
            failures[error] += 1
    passed = trials - sum(failures.values())
    return dict(trials=trials, passed=passed, success_rate=passed/trials, failures=failures,
                mean_ms=round((time.perf_counter() - start) * 1000 / trials, 3))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--model', action='append', help='Repeat for a subset; default: all catalog IDs')
    parser.add_argument('--trials', type=int, default=1)
    parser.add_argument('--max-requests', type=int, default=30, help='Live budget (default 30, hard limit 300)')
    parser.add_argument('--reasoning-effort', choices=['low', 'medium', 'high'])
    args = parser.parse_args(argv)
    try:
        available = catalog()
    except (OSError, subprocess.SubprocessError):
        available = []
    models = list(dict.fromkeys(args.model or available))
    if not available or not set(models).issubset(available):
        print(json.dumps({'error': 'unknown_model' if available else 'catalog_unavailable'}))
        return 2
    budget = len(models) * args.trials * 3
    report = dict(live=args.live, models=models, trials=args.trials, requests=0,
                  planned_max=budget, max_requests=args.max_requests, reasoning_effort=args.reasoning_effort)
    if not 1 <= args.max_requests <= 300 or args.trials < 1 or (args.live and budget > args.max_requests):
        print(json.dumps(dict(report, error='invalid_or_exceeded_budget')))
        return 2
    failed = False
    if args.live:
        report['results'] = {}
        options = {'reasoning_effort': args.reasoning_effort} if args.reasoning_effort else {}
        for model in models:
            def ask(messages, tools, model=model):
                if report['requests'] >= args.max_requests:
                    raise RuntimeError
                report['requests'] += 1
                return transport.complete(model, messages, tools=tools, **options)['choices'][0]

            metrics = {kind: measure(ask, kind, args.trials) for kind in ('plain', 'tool')}
            report['results'][model] = metrics
            failed |= any(bool(row['failures']) for row in metrics.values())
    print(json.dumps(report, sort_keys=True))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
