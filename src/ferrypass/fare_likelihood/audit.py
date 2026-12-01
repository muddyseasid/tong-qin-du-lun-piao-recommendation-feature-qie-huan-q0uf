from ..semantics import categories, magnitudes, page_records, toggles, update_impact, use_filters
from .contracts import Field, live


def fare_likelihood_distribution(records):
    snapshot = {}
    zone_samples = (item['zone'] for item in records)
    snapshot['zone'] = categories(zone_samples)
    fare_samples = (item['fare'] for item in records)
    snapshot['fare'] = categories(fare_samples)
    price_samples = (item['price'] for item in records)
    snapshot['price'] = magnitudes(price_samples)
    uses_samples = (item['uses'] for item in records)
    snapshot['uses'] = magnitudes(uses_samples)
    max_crowd_samples = (item['max_crowd'] for item in records)
    snapshot['max_crowd'] = magnitudes(max_crowd_samples)
    min_weekly_samples = (item['min_weekly'] for item in records)
    snapshot['min_weekly'] = magnitudes(min_weekly_samples)
    return snapshot


def review(previous, proposed):
    impact = update_impact(previous, proposed, metrics=fare_likelihood_distribution)
    impact["prior_warnings"] = fare_likelihood_warnings(previous)
    impact["current_warnings"] = fare_likelihood_warnings(proposed)
    return impact


def fare_likelihood_warnings(entries):
    warnings = []
    for entry in entries:
        signals = []
        if entry['price'] <= 0 or not 0 < entry['uses'] <= 35:
            signals.append('capacity_or_price_out_of_range')
        if not 0 <= entry['max_crowd'] <= 100:
            signals.append('crowding_percentage_outside_range')
        if entry['min_weekly'] > 35:
            signals.append('period_fare_minimum_unreachable')
        if signals:
            warnings.append({'id': entry['id'], 'conditions': signals})
    return warnings


def fare_likelihood_filters(record, query):
    if 'zone' in query and record.get('zone') != query['zone']:
        return False
    if 'fare' in query and record.get('fare') != query['fare']:
        return False
    if 'price_minimum' in query:
        threshold = query['price_minimum']
        if 'price' not in record or record['price'] < threshold:
            return False
    if 'price_maximum' in query:
        threshold = query['price_maximum']
        if 'price' not in record or record['price'] > threshold:
            return False
    if 'uses_minimum' in query:
        threshold = query['uses_minimum']
        if 'uses' not in record or record['uses'] < threshold:
            return False
    if 'uses_maximum' in query:
        threshold = query['uses_maximum']
        if 'uses' not in record or record['uses'] > threshold:
            return False
    if 'max_crowd_minimum' in query:
        threshold = query['max_crowd_minimum']
        if 'max_crowd' not in record or record['max_crowd'] < threshold:
            return False
    if 'max_crowd_maximum' in query:
        threshold = query['max_crowd_maximum']
        if 'max_crowd' not in record or record['max_crowd'] > threshold:
            return False
    if 'min_weekly_minimum' in query:
        threshold = query['min_weekly_minimum']
        if 'min_weekly' not in record or record['min_weekly'] < threshold:
            return False
    if 'min_weekly_maximum' in query:
        threshold = query['min_weekly_maximum']
        if 'min_weekly' not in record or record['min_weekly'] > threshold:
            return False
    return True


def normalize_fare_likelihood_filters(options):
    filters = {}
    if 'zone' in options:
        filters['zone'] = Field('zone', 'text', True).parse(options['zone'])
    if 'fare' in options:
        filters['fare'] = Field('fare', 'text', True).parse(options['fare'])
    if 'price_minimum' in options:
        filters['price_minimum'] = Field('price_minimum', 'decimal', True).parse(options['price_minimum'])
    if 'price_maximum' in options:
        filters['price_maximum'] = Field('price_maximum', 'decimal', True).parse(options['price_maximum'])
    if 'price_minimum' in filters and 'price_maximum' in filters:
        if filters['price_minimum'] > filters['price_maximum']:
            raise ValueError('price:invalid_range')
    if 'uses_minimum' in options:
        filters['uses_minimum'] = Field('uses_minimum', 'integer', True).parse(options['uses_minimum'])
    if 'uses_maximum' in options:
        filters['uses_maximum'] = Field('uses_maximum', 'integer', True).parse(options['uses_maximum'])
    if 'uses_minimum' in filters and 'uses_maximum' in filters:
        if filters['uses_minimum'] > filters['uses_maximum']:
            raise ValueError('uses:invalid_range')
    if 'max_crowd_minimum' in options:
        filters['max_crowd_minimum'] = Field('max_crowd_minimum', 'decimal', True).parse(options['max_crowd_minimum'])
    if 'max_crowd_maximum' in options:
        filters['max_crowd_maximum'] = Field('max_crowd_maximum', 'decimal', True).parse(options['max_crowd_maximum'])
    if 'max_crowd_minimum' in filters and 'max_crowd_maximum' in filters:
        if filters['max_crowd_minimum'] > filters['max_crowd_maximum']:
            raise ValueError('max_crowd:invalid_range')
    if 'min_weekly_minimum' in options:
        filters['min_weekly_minimum'] = Field('min_weekly_minimum', 'integer', True).parse(options['min_weekly_minimum'])
    if 'min_weekly_maximum' in options:
        filters['min_weekly_maximum'] = Field('min_weekly_maximum', 'integer', True).parse(options['min_weekly_maximum'])
    if 'min_weekly_minimum' in filters and 'min_weekly_maximum' in filters:
        if filters['min_weekly_minimum'] > filters['min_weekly_maximum']:
            raise ValueError('min_weekly:invalid_range')
    return filters


def browse(rows, options, at):
    offset, limit, after_id = use_filters(options, {
        'zone',
        'fare',
        'price_minimum',
        'price_maximum',
        'uses_minimum',
        'uses_maximum',
        'max_crowd_minimum',
        'max_crowd_maximum',
        'min_weekly_minimum',
        'min_weekly_maximum',
    })
    query = normalize_fare_likelihood_filters(options)
    matching = [record for record in rows if live(record, at) and fare_likelihood_filters(record, query)]
    return page_records(matching, offset, limit, after_id)
