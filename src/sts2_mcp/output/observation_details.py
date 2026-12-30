from sts2_mcp.output.presentation_status import READABLE_STATUSES, validate_presentations
from sts2_mcp.output.value_shapes import project
from sts2_mcp.output.contracts.observation import OBSERVATION, OPTIONAL_OBSERVATION
from sts2_mcp.output.contracts.combat import HEALTH
from sts2_mcp.output.scene_context import SCENES as OBSERVATION_SCENES, scene_context
from sts2_mcp.output.available_tools import public_tools
from sts2_mcp.output.card_format import format_game_cards
from sts2_mcp.output.combat_fields import validate_identities, blade_refs, orb_slots, preview_fields
from sts2_mcp.output.selection_details import selection_details


def observation_details(state):
    result = project(state, {**OBSERVATION, **OPTIONAL_OBSERVATION})
    if (not set(OBSERVATION) <= result.keys() or "status" not in result["screen"]
            or result["scene"] not in OBSERVATION_SCENES
            or result["screen"]["status"] not in ("visible", "covered", "hidden", "not_ready", "not_applicable")):
        raise ValueError("Invalid observation structure.")
    result.update(scene_context(state))
    from sts2_mcp.output.deck_details import deck_observation
    result.update(deck_observation(state))
    from sts2_mcp.output.pile_details import pile_observation
    result.update(pile_observation(state))
    result['available_actions'] = public_tools(result['available_actions'])
    from sts2_mcp.output.card_detail import card_detail_page
    result.update(card_detail_page(state))
    from sts2_mcp.output.relic_detail import relic_detail_page
    result.update(relic_detail_page(state))
    if 'card_detail' in result or 'relic_detail' in result:
        if any(result.get(key) is not None for key in (
            'turn', 'player', 'enemies', 'allies', 'top_bar', 'buttons', 'confirmation', 'map', 'deck', 'cards'
        )) or (result.get('selection') or {}).get('status') not in (None, 'covered'):
            raise ValueError('Detail popup covers the underlying screen.')
    for unit in [result['player'], *(result['enemies'] or []), *(result.get('allies') or [])]:
        if unit is not None:
            unit.update(preview_fields(unit, required=state.get('schema_version', 0) >= 49))
    count = (result.get('top_bar') or {}).get('relic_count')
    if count is not None and count < 0:
        raise ValueError('Invalid relic count.')
    if result['player'] is not None and 'orb_slots' in result['player']:
        result['player']['orb_slots'] = orb_slots(result['player']['orb_slots'], indexed=state.get('schema_version', 0) >= 50)
    if result['player'] is not None and 'sovereign_blades' in result['player']:
        result['player']['sovereign_blades'] = blade_refs(result['player']['sovereign_blades'])
    if result.get('allies') is not None:
        validate_identities(result['allies'], 4294967295)
        for ally in result['allies']:
            if not {'id', 'name', *HEALTH, 'powers'} <= ally.keys() or ally.get('block_shared_with', 'player') != 'player':
                raise ValueError('Invalid public ally.')
    if result.get('map') is not None:
        from sts2_mcp.output.map_details import map_observation
        result['map'] = map_observation(state['map'], scene_context(state),
            require_graph=state.get('schema_version', 0) >= 41)
        map_tools = {'travel_to_node', 'inspect_map', 'close_map', 'inspect_deck', 'inspect_relics', 'inspect_relic_detail', 'inspect_potions', 'inspect_ui', 'open_pause_menu'}
        if result['scene'] != 'combat':
            map_tools |= {'inspect_targets', 'use_potion', 'discard_potion'}
        if (result['screen'] != {'status': 'covered', 'view': 'map'}
                or any(a not in map_tools for a in result['available_actions'])
                or ('travel_to_node' in result['available_actions']) != result['map']['can_travel']):
            raise ValueError('Map is not the exposed action screen.')
    # During native travel the map page can still be identified without a readable summary.
    elif 'travel_to_node' in result['available_actions'] or result['screen'] == {'status': 'visible', 'view': 'map'}:
        raise ValueError('Missing map summary.')
    if result.get("selection") is not None:
        result["selection"] = selection_details(result["selection"])
    if result.get('rewards') is not None:
        from sts2_mcp.output.reward_details import rewards_details
        result['rewards'] = rewards_details(result['rewards'])
    elif result['scene'] == 'rewards':
        raise ValueError('Missing rewards state.')
    if result.get('rest_site') is not None:
        from sts2_mcp.output.rest_site_details import rest_site_summary
        result['rest_site'] = rest_site_summary(result['rest_site'])
    elif result['scene'] == 'rest_site':
        raise ValueError('Missing rest site state.')
    if result.get('treasure') is not None:
        from sts2_mcp.output.treasure_details import treasure_details
        result['treasure'] = treasure_details(result['treasure'])
    elif result['scene'] == 'treasure':
        raise ValueError('Missing treasure state.')
    if result.get('shop') is not None:
        from sts2_mcp.output.shop_details import shop_details
        result['shop'] = shop_details(result['shop'])
    elif result['scene'] == 'shop':
        raise ValueError('Missing shop state.')
    if result.get('ancient') is not None:
        from sts2_mcp.output.ancient_details import ancient_details
        from sts2_mcp.output.ancient_presets import ancient_summary
        result['ancient'] = ancient_summary(ancient_details(result['ancient'],
            require_warning=state.get('schema_version', 0) >= 46))
        if result['ancient']['status'] in READABLE_STATUSES and (result['scene'] != 'ancient' or result['screen'] != {'status': 'visible'}):
            raise ValueError('Ancient is not the exposed screen.')
    elif result['scene'] == 'ancient':
        raise ValueError('Missing ancient state.')
    if result.get('event') is not None:
        from sts2_mcp.output.event_details import event_details
        from sts2_mcp.output.event_presets import event_summary
        result['event'] = event_summary(event_details(result['event']))
        if result['event']['status'] in READABLE_STATUSES and (result['scene'] != 'event' or result['screen'] != {'status': 'visible'}):
            raise ValueError('Event is not the exposed screen.')
    elif result['scene'] == 'event':
        raise ValueError('Missing event state.')
    if result.get('divination') is not None:
        from sts2_mcp.output.divination_details import divination_details
        from sts2_mcp.output.event_presets import divination_summary
        result['divination'] = divination_summary(divination_details(state['divination'],
            require_text=state.get('schema_version', 0) >= 45))
        if result['divination']['status'] in READABLE_STATUSES and (result['scene'] != 'event'
                or result['screen'] != {'status': 'visible', 'view': 'divination'}
                or (result.get('event') or {}).get('status') != 'covered'):
            raise ValueError('Divination is not the exposed screen.')
        if result['divination'].get('grid') is not None:
            result['divination']['grid'].pop('image', None)
    if result['screen'].get('view') == 'divination' and result.get('divination') is None:
        raise ValueError('Missing divination state.')
    if result.get('confirmation') is not None:
        from sts2_mcp.output.confirmation_details import confirmation_details
        result['confirmation'] = confirmation_details(result['confirmation'])
        from sts2_mcp.output.pause_menu import COVERED_FIELDS
        from_pause = result['confirmation'].get('source') == 'pause_menu'
        invalid_origin = (result['scene'] in {'main_menu', 'run_result'} if from_pause
                          else result['scene'] != 'event' or (result.get('event') or {}).get('status') != 'covered')
        covered_pages = ('selection', 'rewards', 'rest_site', 'treasure', 'shop', 'ancient', 'divination', 'event')
        if (invalid_origin or result['screen'] != {'status': 'visible', 'view': 'confirmation'}
                or any(action != 'respond_to_confirmation' for action in result['available_actions'])
                or any(result.get(key) is not None for key in COVERED_FIELDS)
                or any((result.get(key) or {}).get('status') not in (None, 'covered') for key in covered_pages)
                or result['available_actions'] and not any(option['enabled'] for option in result['confirmation']['options'])):
            raise ValueError('Confirmation is not the exposed screen.')
    elif ('respond_to_confirmation' in result['available_actions']
          or result['screen'] == {'status': 'visible', 'view': 'confirmation'}):
        raise ValueError('Missing abandonment confirmation.')
    from sts2_mcp.output.pause_menu import validate_pause_menu
    validate_pause_menu(state, result)
    from sts2_mcp.output.character_select import validate_character_select
    validate_character_select(state, result)
    from sts2_mcp.output.run_ending_details import validate_ending, result_details, result_summary
    for key in ('run_result', 'timeline'):
        if state.get(key) is not None:
            result[key] = result_summary(result_details(state[key],
                require_complete=state.get('schema_version', 0) >= 47), card_mode='face_full')
    from sts2_mcp.output.main_menu import validate_main_menu
    validate_main_menu(state, result)
    from sts2_mcp.output.compendium import validate_compendium
    validate_compendium(state, result)
    return format_game_cards(validate_presentations(validate_ending(result)), shop_mode="face_full", deck_mode='face_full',
                             pile_mode='face_full', selection_mode='face_full', result_mode='face_full')


def inspect_relic_detail(state, arguments):
    if (arguments or {}).get('close'):
        result = observation_details(state)
        if 'relic_detail' in result:
            raise ValueError('Relic detail is still open.')
        return result
    from sts2_mcp.output.relic_detail import relic_detail_page
    page = relic_detail_page(state, full=True)
    if not page:
        raise ValueError('Missing relic detail.')
    return {**scene_context(state), 'available_actions': state['available_actions'], **page}
