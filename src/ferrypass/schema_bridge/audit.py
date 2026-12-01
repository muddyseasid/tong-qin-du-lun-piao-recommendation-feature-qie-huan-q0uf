from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def schema_bridge_distribution(records):
    snapshot = {}
    version_samples = (item['version'] for item in records)
    snapshot['version'] = categories(version_samples)
    percent_scale_samples = (item['percent_scale'] for item in records)
    snapshot['percent_scale'] = magnitudes(percent_scale_samples)
    trip_multiplier_samples = (item['trip_multiplier'] for item in records)
    snapshot['trip_multiplier'] = magnitudes(trip_multiplier_samples)
    enabled_samples = (item['enabled'] for item in records)
    snapshot['enabled'] = toggles(enabled_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=schema_bridge_distribution)
    impact["prior_warnings"] = schema_bridge_warnings(previous)
    impact["current_warnings"] = schema_bridge_warnings(proposed)
    return impact


def schema_bridge_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['percent_scale'] <= 0 or entry['trip_multiplier'] <= 0:
            signals.append('conversion_not_monotonic')
        if entry['trip_multiplier'] > 14:
            signals.append('unexpected_legacy_trip_scale')
        if not entry['enabled']:
            signals.append('disabled_version_decoder')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def schema_bridge_filters(record, query):
    if 'version' in query and record.get('version') != query['version']:
        return False
    if 'percent_scale_minimum' in query:
        threshold = query['percent_scale_minimum']
        if 'percent_scale' not in record or record['percent_scale'] < threshold:
            return False
    if 'percent_scale_maximum' in query:
        threshold = query['percent_scale_maximum']
        if 'percent_scale' not in record or record['percent_scale'] > threshold:
            return False
    if 'trip_multiplier_minimum' in query:
        threshold = query['trip_multiplier_minimum']
        if 'trip_multiplier' not in record or record['trip_multiplier'] < threshold:
            return False
    if 'trip_multiplier_maximum' in query:
        threshold = query['trip_multiplier_maximum']
        if 'trip_multiplier' not in record or record['trip_multiplier'] > threshold:
            return False
    if 'enabled' in query and record.get('enabled') != query['enabled']:
        return False
    return True


def normalize_schema_bridge_filters(options):
    filters = {}
    if 'version' in options:
        filters['version'] = Field('version', 'text', True).parse(options['version'])
    if 'percent_scale_minimum' in options:
        filters['percent_scale_minimum'] = Field('percent_scale_minimum', 'decimal', True).parse(options['percent_scale_minimum'])
    if 'percent_scale_maximum' in options:
        filters['percent_scale_maximum'] = Field('percent_scale_maximum', 'decimal', True).parse(options['percent_scale_maximum'])
    if 'percent_scale_minimum' in filters and 'percent_scale_maximum' in filters:
        if filters['percent_scale_minimum'] > filters['percent_scale_maximum']:
            raise ValueError('percent_scale:invalid_range')
    if 'trip_multiplier_minimum' in options:
        filters['trip_multiplier_minimum'] = Field('trip_multiplier_minimum', 'integer', True).parse(options['trip_multiplier_minimum'])
    if 'trip_multiplier_maximum' in options:
        filters['trip_multiplier_maximum'] = Field('trip_multiplier_maximum', 'integer', True).parse(options['trip_multiplier_maximum'])
    if 'trip_multiplier_minimum' in filters and 'trip_multiplier_maximum' in filters:
        if filters['trip_multiplier_minimum'] > filters['trip_multiplier_maximum']:
            raise ValueError('trip_multiplier:invalid_range')
    if 'enabled' in options:
        filters['enabled'] = Field('enabled', 'flag', True).parse(options['enabled'])
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'version',
        'percent_scale_minimum',
        'percent_scale_maximum',
        'trip_multiplier_minimum',
        'trip_multiplier_maximum',
        'enabled',
    })
    query = normalize_schema_bridge_filters(options)
    matching = [record for record in rows if live(record, at) and schema_bridge_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
