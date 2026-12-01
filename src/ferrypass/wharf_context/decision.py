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
    if issue:
        return outcome(reasons={'access': issue}, wharf=wharf, zone=None, rider=rider)
    return outcome([access['id']], wharf=wharf, zone=access['zone'], rider=rider)
