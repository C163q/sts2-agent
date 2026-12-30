from sts2_mcp.output.response_pipeline import decode_success
from sts2_mcp.tool_registry import NATIVE_TOOLS
from sts2_mcp.request_arguments import normalize_request
import argparse
import json
import os
import time
import uuid
from pathlib import Path


from sts2_mcp.output.player_output import (
    CARD_VALUE_NOTE, ENEMY_ATTACK_INTENT_NOTE, player_result, share_hand_tips,
    share_indexed_tips, share_potion_tips,
)


class Client:
    def __init__(self, directory, timeout=40, *, check_cancelled=None):
        self.directory = Path(directory)
        self.timeout = timeout
        self.check_cancelled = check_cancelled or (lambda: None)

    def call(self, operation, expected_state=None, request_id=None, arguments=None, *, response_options=None):
        self.check_cancelled()
        request_id = request_id or uuid.uuid4().hex
        if len(request_id) != 32 or uuid.UUID(hex=request_id).hex != request_id:
            raise ValueError("Request id must be a lowercase UUID hex string.")
        request = {"id": request_id, "operation": operation}
        if expected_state is not None:
            request["expected_state"] = expected_state
        if arguments is not None:
            request["arguments"] = arguments
        if response_options is not None:
            request["response_options"] = response_options
        requests = self.directory / "requests"
        responses = self.directory / "responses"
        requests.mkdir(parents=True, exist_ok=True)
        responses.mkdir(parents=True, exist_ok=True)
        target = requests / (request_id + ".json")
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(request))
        self.check_cancelled()
        os.replace(temporary, target)
        deadline = time.monotonic() + self.timeout
        response = responses / target.name
        retry_until = None
        while time.monotonic() < deadline:
            self.check_cancelled()
            if response.exists():
                try:
                    contents = response.read_text(encoding="utf-8")
                except PermissionError:
                    if os.name != "nt":
                        raise
                    # A newly published response may still be briefly locked on Windows.
                    now = time.monotonic()
                    if retry_until is None:
                        retry_until = now + 0.5
                    if now >= retry_until:
                        raise
                else:
                    result = json.loads(contents)
                    if result["id"] != request_id:
                        raise RuntimeError("Response id mismatch.")
                    return result
            time.sleep(0.025)
        raise TimeoutError(f"No response to {operation}; execution outcome unknown, do not retry automatically.")


def main():
    parser = argparse.ArgumentParser(description="调用最小验证原型的文件工具接口。")
    parser.add_argument("--ipc-dir", required=True, type=Path)
    parser.add_argument("operation", choices=tuple(name for name in NATIVE_TOOLS if name != 'capture_screenshot') + ('close_deck', 'start_test_combat'))
    parser.add_argument("--pile", choices=("draw", "discard", "exhaust"))
    parser.add_argument("--preset", choices=("default", "full", "summary"), help="牌组／牌堆默认 default；战斗对象／药水默认 full")
    parser.add_argument("--slot-indices", nargs="*", type=int, help="药水的原始槽位；省略取全部，空列表不取槽位")
    parser.add_argument('--card-ids', nargs='*', help='卡牌总览整数 ID、牌组 deck:N 或战斗牌堆 pile:N 实例 ID；省略取全部，空列表不取卡牌')
    parser.add_argument("--sources", nargs="*", help="战斗对象来源路径；省略取全部，空列表不取对象")
    parser.add_argument("--view-upgrades", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--sort-by", choices=("obtained", "type", "rarity", "cost", "name"))
    parser.add_argument("--pool", help="卡牌总览卡池，none 取消选择")
    parser.add_argument("--search")
    for option in ("types", "rarities", "costs"):
        parser.add_argument("--" + option, nargs="*")
    parser.add_argument("--view-stats", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument("--multiplayer-cards", action=argparse.BooleanOptionalAction, default=None)
    direction = parser.add_mutually_exclusive_group()
    direction.add_argument("--descending", dest="descending", action="store_const", const=True, default=None)
    direction.add_argument("--ascending", dest="descending", action="store_const", const=False)
    parser.add_argument("--expected-state")
    parser.add_argument("--card-id", help="卡牌 ID，详情工具也接受 deck:N 或 card:N")
    parser.add_argument("--floors", type=int, nargs="*", help="历史记录中要查看的楼层")
    parser.add_argument("--player-index", type=int, help="历史记录中的玩家头像下标")
    parser.add_argument("--entry-id", type=int, help="怪物图鉴的条目 ID")
    parser.add_argument("--relic-id", type=int, help="遗物收集页的条目 ID")
    parser.add_argument("--relic-index", type=int, help="遗物栏或历史页遗物的下标")
    parser.add_argument("--close", action="store_true", default=None, help="关闭遗物详情")
    parser.add_argument("--character-id", help="选角页角色或怪物图鉴统计筛选 ID")
    parser.add_argument("--direction", choices=("previous", "next", "increase", "decrease"),
                        help="卡牌或遗物详情翻页、调整进阶的方向")
    parser.add_argument("--repeat", type=int, help="调整进阶的点击次数，默认 1")
    parser.add_argument('--cards', type=json.loads, help='play_cards 的有序 JSON 数组，每项含 card_id 和可选 target_id')
    parser.add_argument("--potion-slot", type=int)
    parser.add_argument("--target-id", help="战斗生物整数 ID，或药水特殊目标 merchant")
    parser.add_argument("--reward-id", type=int)
    parser.add_argument("--node-id")
    parser.add_argument("--item-id", type=int)
    parser.add_argument("--open-only", action="store_true", default=None)
    parser.add_argument("--option-id")
    parser.add_argument("--view", choices=("battlefield", "selection"))
    parser.add_argument("--option", choices=("confirm", "cancel"))
    parser.add_argument("--tool", choices=("big", "small"))
    parser.add_argument("--x", type=int)
    parser.add_argument("--y", type=int)
    parser.add_argument("--raw", action="store_true", help="输出保留状态令牌等控制信息的原始响应")
    args = parser.parse_args()
    detail = args.operation in {'inspect_card_detail', 'inspect_relic_detail', 'inspect_run_result'}
    if args.operation != 'inspect_relic_detail' and any(v is not None for v in (args.relic_id, args.relic_index, args.close)):
        parser.error('--relic-id, --relic-index and --close require inspect_relic_detail.')
    if args.card_id is not None and not (args.operation == 'inspect_card_detail' and args.card_id.startswith(('deck:', 'card:'))):
        try:
            args.card_id = int(args.card_id)
        except ValueError:
            parser.error('--card-id requires an integer or a card detail ID.')
    if args.direction is not None:
        directions = {'inspect_card_detail': ('previous', 'next'), 'inspect_relic_detail': ('previous', 'next'),
                      'adjust_ascension': ('increase', 'decrease')}
        if args.direction not in directions.get(args.operation, ()):
            parser.error('--direction requires previous/next for inspect_card_detail or inspect_relic_detail or increase/decrease for adjust_ascension.')
    if args.character_id is not None and args.operation not in ('select_character', 'compendium_option'):
        parser.error('--character-id requires select_character or compendium_option.')
    if args.entry_id is not None and args.operation != 'compendium_option':
        parser.error('--entry-id requires compendium_option.')
    if args.player_index is not None and args.operation != 'compendium_option':
        parser.error('--player-index requires compendium_option.')
    if args.floors is not None and args.operation != 'inspect_run_result':
        parser.error('--floors requires inspect_run_result.')
    request_sent = False
    try:
        arguments = {key: getattr(args, key) for key in ("pile", "view_upgrades", "sort_by", "descending", "card_id", "potion_slot", "target_id", "option_id", "view", "reward_id", "open_only", "item_id", "tool", "x", "y", "option", "node_id", "character_id", "entry_id", "floors", "player_index", "relic_id", "relic_index", "close")
                     if getattr(args, key) is not None}
        if args.operation in {'choose_ancient_option', 'choose_event_option'} and args.option_id is not None:
            arguments['option_id'] = int(args.option_id)
        if args.target_id is not None and args.target_id.isascii() and args.target_id.isdecimal():
            arguments["target_id"] = int(args.target_id)
        library = args.operation == 'inspect_card_library'
        browsing = library or args.operation in {'inspect_deck', 'inspect_pile'}
        for key in ('pool', 'search', 'types', 'rarities', 'costs', 'view_stats', 'multiplayer_cards'):
            if (value := getattr(args, key)) is not None:
                if not library:
                    raise ValueError(f'{key} requires inspect_card_library.')
                arguments[key] = None if key == 'pool' and value == 'none' else value
        if args.direction is not None:
            arguments['direction'] = args.direction
        if args.repeat is not None:
            if args.operation != 'adjust_ascension':
                raise ValueError('--repeat is supported only for adjust_ascension.')
            arguments['repeat'] = args.repeat
        if args.operation in ('adjust_ascension', 'compendium_option'):
            arguments = normalize_request(NATIVE_TOOLS[args.operation], arguments).native_arguments
        batch = args.operation == 'play_cards'
        if args.cards is not None:
            if not batch: raise ValueError('--cards is supported only for play_cards.')
            arguments['cards'] = args.cards
        closing = args.operation == 'close_card_view' or args.close is True
        combatants = args.operation == 'inspect_combatants'
        potions = args.operation == 'inspect_potions'
        if args.preset is not None and not (browsing or closing or combatants or potions or batch or detail):
            raise ValueError('--preset is supported for inspect_run_result, inspect_card_library, inspect_deck, inspect_pile, inspect_card_detail, inspect_relic_detail, close_card_view, inspect_combatants, inspect_potions and play_cards.')
        if args.card_ids is not None:
            if not browsing:
                raise ValueError('--card-ids is supported for inspect_card_library, inspect_deck and inspect_pile.')
            arguments['card_ids'] = list(map(int, args.card_ids)) if library else args.card_ids
        if args.sources is not None and not combatants:
            raise ValueError('--sources is supported for inspect_combatants.')
        if args.slot_indices is not None and not potions:
            raise ValueError('--slot-indices is supported for inspect_potions.')
        if potions:
            if arguments:
                raise ValueError('inspect_potions accepts only --preset and --slot-indices.')
            normalized = normalize_request(NATIVE_TOOLS[args.operation], {
                'preset': args.preset or 'full', **({'slot_indices': args.slot_indices} if args.slot_indices is not None else {})})
            arguments = normalized.native_arguments
        if combatants:
            if arguments:
                raise ValueError('inspect_combatants accepts only --preset and --sources.')
            normalized = normalize_request(NATIVE_TOOLS[args.operation], {
                'preset': args.preset or 'full', **({'sources': args.sources} if args.sources is not None else {})})
            settings = normalized.output_arguments
            arguments = normalized.native_arguments
        if browsing or closing or batch or detail:
            default = 'full' if args.operation == 'inspect_run_result' else 'default'
            normalized = normalize_request(NATIVE_TOOLS[args.operation], {**arguments, 'preset': args.preset or default})
            arguments = normalized.native_arguments
        request_sent = True
        request_options = {'response_options': {'include_divination_image': False}} if closing and not args.raw else {}
        result = Client(args.ipc_dir).call(args.operation, args.expected_state, arguments=arguments or None, **request_options)
        if not isinstance(result, dict) or type(result.get("ok")) is not bool:
            raise ValueError("Invalid game response.")
        if potions and result['ok'] and not args.raw:
            payload = normalized.project(decode_success(args.operation, result['state'], arguments, include_observation=True))
        elif combatants and result['ok'] and not args.raw:
            from sts2_mcp.output.combatant_presets import combatant_preset
            from sts2_mcp.output.presets import apply_preset
            payload = decode_success(args.operation, result['state'], arguments, include_observation=True)
            payload = combatant_preset(payload, **settings)
            payload = apply_preset(payload, 'default' if args.preset == 'default' or settings['preset'] == 'summary' else 'full')
        elif (browsing or closing or batch or detail) and result['ok'] and not args.raw:
            payload = normalized.project(decode_success(args.operation, result['state'], arguments, include_observation=True))
        else:
            payload = result if args.raw else (
                decode_success(args.operation, result['state'], arguments, include_observation=True)
                if result['ok'] else player_result(result, operation=args.operation, arguments=arguments))
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as error:
        local_argument_error = (args.operation in {'inspect_run_result', 'inspect_card_library', 'inspect_deck', 'inspect_pile', 'inspect_card_detail', 'inspect_relic_detail', 'close_card_view', 'inspect_combatants', 'inspect_potions', 'play_cards'} or args.cards is not None) and not request_sent and isinstance(error, ValueError)
        code = 'invalid_request' if local_argument_error else 'timeout' if isinstance(error, TimeoutError) else 'transport_error'
        result = {"ok": False, "error": {"code": code, "message": str(error)}}
        if local_argument_error: result['error']['public_message'] = str(error)
        payload = result if args.raw else player_result(result)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    if not result["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
