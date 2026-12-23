"""Perplexity Computer effort controls, separate from modes and speeds."""
import json

LEVELS = ('minimal', 'low', 'medium', 'high', 'xhigh', 'max')


def requested(kwargs):
    values = set()
    for source in (kwargs, kwargs.get('extra_body') or {}):
        config = source.get('reasoning') or {}
        if not isinstance(config, dict) or config.get('enabled', True) is not True or 'max_tokens' in config:
            raise ValueError('Unsupported Perplexity reasoning setting; select an effort or unset reasoning')
        for value in (source.get('reasoning_effort'), config.get('effort')):
            if value is not None:
                if value not in LEVELS:
                    raise ValueError('Unsupported Perplexity reasoning effort')
                values.add(value)
    if len(values) > 1:
        raise ValueError('Conflicting Perplexity reasoning efforts')
    return next(iter(values), None)


def levels(model, invoke):
    """Efforts this model or speed actually offers, from `computer models --json --efforts`."""
    result = invoke(['models', '--json', '--efforts'], b'', 10)
    try:
        if not result.returncode:
            for row in json.loads(result.stdout)['models']:
                if row['model'] == model or any(s['model'] == model for s in row.get('speeds') or []):
                    if isinstance(row.get('efforts'), list):
                        return tuple(level for level in LEVELS if level in row['efforts'])
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    raise ValueError('Cannot verify reasoning efforts; select an explicit model from computer models --efforts or unset effort')
