from ..semantics import count, outcome, text


def gate_access(rows, wharf, walking):
    schedules = [row for row in rows if row['wharf'] == wharf]
    if not schedules:
        return None, 'wharf_unknown'
    if any(not item['available'] for item in schedules):
        return None, 'wharf_unavailable'
    zones = {entry['zone'] for entry in schedules}
    if len(zones) != 1:
        return None, 'wharf_zone_conflict'
    platform = min(schedules, key=lambda entry: (entry['minutes'], entry['id']))
    if walking > platform['minutes']:
        return None, 'walk_time_exceeds_limit'
    return platform, None


def evaluate(rows, request, upstream, at):
    wharf = text(request, 'wharf')
    walk = count(request, 'walk_minutes', lower=0, upper=180)
    access, issue = gate_access(rows, wharf, walk)
    rider = text(request, 'rider')
    reasons = {}
    if issue:
        reasons['access'] = issue
    result = outcome([access['id']] if access else [], reasons=reasons, wharf=wharf,
                     zone=access['zone'] if access else None, rider=rider)
    if request.get('return_wharf') is None:
        return result
    result['return_wharf'] = text(request, 'return_wharf')
    returning, return_issue = gate_access(rows, result['return_wharf'], walk)
    if return_issue:
        result['reasons']['return_access'] = return_issue
    result['return_zone'] = returning['zone'] if returning else None
    return result
