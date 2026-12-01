from collections import defaultdict

from .contracts import seconds_until
from ..semantics import outcome


def read_watermark(records, spec, at):
    options, excluded = defaultdict(list), {}
    for signal in records:
        version = signal['version']
        if signal['rider'] != spec['rider'] or signal['wharf'] != spec['wharf'] or version not in spec['ttl']:
            continue
        age = seconds_until(at, signal['seen'])
        if age < 0 or not signal['trust']:
            excluded[signal['id']] = 'future_or_untrusted_observation'
        elif age > spec['ttl'][version] * 60:
            excluded[signal['id']] = 'feature_expired'
        else:
            options[version].append(signal)
    dated = {version: sorted(entries, key=lambda item: (item['seen'], item['id']), reverse=True)
             for version, entries in options.items()}
    return dated, excluded


def evaluate(rows, request, upstream, at):
    spec = upstream['feature_contract']
    available, blocked = read_watermark(rows, spec, at)
    return outcome([available[key][0]['id'] for key in spec['versions'] if key in available],
                   reasons={**spec['reasons'], **blocked}, available=available, versions=spec['versions'],
                   zone=spec.get('zone'))
