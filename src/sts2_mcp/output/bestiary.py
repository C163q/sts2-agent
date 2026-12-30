"""The Bestiary sidebar and the currently displayed actions or statistics."""
from collections import Counter

from sts2_mcp.output.value_shapes import TEXT, project

ENTRY = {'id': int, 'category': str, 'status': str, 'name': str, 'rank': str, 'enabled': bool}
FILTER = {'id': str, 'enabled': bool}
STATS = {'character_id': str, 'filters': [FILTER], 'encounters': int, 'kills': int, 'deaths': int,
         'win_rate': str, 'quote': TEXT}


def entries(value):
    result = project(value, [ENTRY])
    for index, entry in enumerate(result):
        if entry.get('id') != index or not entry.get('category'):
            raise ValueError('Invalid Bestiary entry position.')
        if 'status' in entry:
            if entry['status'] != 'unknown' or set(entry) != {'status', 'category', 'id'}:
                raise ValueError('Exposed an unknown Bestiary entry.')
        elif (not entry.get('name') or 'enabled' not in entry
              or entry.get('rank') not in ('normal', 'elite', 'boss')):
            raise ValueError('Invalid Bestiary entry.')
    return result


def _statistics(raw):
    stats = project(raw, STATS)
    if (set(stats) != set(STATS) or any(set(f) != set(FILTER) or not f['id'] for f in stats['filters'])
            or stats['kills'] < 0 or stats['deaths'] < 0 or stats['encounters'] != stats['kills'] + stats['deaths']
            or not stats['win_rate'].endswith('%')):
        raise ValueError('Invalid Bestiary stats.')
    ids = [f['id'] for f in stats['filters']]
    if (len(ids) != len(set(ids)) or stats['character_id'] not in ids
            or stats['character_id'] == 'all' and stats['quote'] is not None):
        raise ValueError('Invalid Bestiary character filter.')
    return stats


def read_panel(value, page, visible):
    if not visible:
        if {'notice', 'entries', 'selected_id', 'mode', 'moves', 'stats'} & value.keys():
            raise ValueError('Unready Bestiary exposes content.')
        return set()
    if 'notice' in value:
        page['notice'] = project(value['notice'], str)
    rows = page['entries'] = entries(value['entries'])
    if 'selected_id' not in value:
        if {'mode', 'moves', 'stats'} & value.keys() or any(row.get('enabled') for row in rows):
            raise ValueError('Missing Bestiary selection.')
        return set()
    index = page['selected_id'] = project(value['selected_id'], int)
    if not 0 <= index < len(rows) or 'status' in rows[index]:
        raise ValueError('Invalid Bestiary selection.')
    mode = page['mode'] = value['mode']
    if mode == 'stats' and 'moves' not in value:
        page['stats'] = _statistics(value['stats'])
        return {'view_actions'}
    if mode == 'actions' and 'stats' not in value:
        page['moves'] = project(value['moves'], [str])
        return {'view_stats'}
    raise ValueError('Bestiary mode and visible panel disagree.')


def summary(page):
    result = {key: value for key, value in page.items() if key != 'entries'}
    if 'entries' in page:
        rows = page['entries']
        result['categories'] = dict(Counter(row['category'] for row in rows))
        if 'selected_id' in page:
            result['selected'] = rows[result.pop('selected_id')]
    return result
