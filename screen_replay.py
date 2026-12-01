"""Offline screen recognition audit. Never opens a game or sends input."""
import argparse
import json
from pathlib import Path
from PIL import Image
from civbot import Frame
import menus
import production
import scene_recognition


CASES = {
    'irrigation_civilization_note':'popup',
    'irrigation_complete_note':'popup',
    'failure_id_worker':'popup',
    'irrigation_hidden_note':'map',
    'idle_temple_rome':'popup',
    'idle_temple_carthage':'popup',
    'idle_civil_war':'popup',
    'city_name_identity_stop': 'popup',
    'enter_guard_ocean_map': 'map',
    'enter_guard_options_overlay': 'popup',
    'overnight_greeting_roman': 'continue',
    'overnight_greeting_indian': 'continue',
    'overnight_founding': 'continue',
    'overnight_notice_mapmaking': 'popup',
    'overnight_notice_french': 'popup',
    'overnight_diplomacy_lincoln': 'diplomacy',
    'overnight_diplomacy_alexander': 'diplomacy',
    'failure_powergraph': 'continue',
    'failure_powergraph_2': 'continue',
    'failure_powergraph_3': 'continue',
    'failure_production_overlay': 'production',
    'failure_empty_panel': 'map',
    'failure_production_small_stall': 'production',
    'failure_end_turn': 'map',
    'failure_newspaper': 'continue',
    'failure_emissary': 'emissary',
    'emissary_zulu_false_stall': 'emissary',
    'failure_production_zimbabwe': 'production',
    'runtime_government': 'government',
    'runtime_popup': 'popup',
    'runtime_production': 'production',
    'runtime_science': 'science',
    'runtime_science_spacing': 'science',
    **{f'runtime_diplomacy_{color}': 'diplomacy' for color in
       ('158_211_211', '223_223_170', '239_166_109')},
    **{f'longrun_worker_{i}': ('defeat' if i in (2, 4, 11) else 'diplomacy')
       for i in range(1, 13)},
    'newspaper_flash': 'continue',
    'newspaper_extra_variant': 'continue',
    'quiz_failure': 'continue',
    'world_ranking': 'continue',
    'diplomacy_yellow': 'diplomacy',
    'diplomacy_yellow_greeting': 'diplomacy',
    'technology_notice_14': 'popup',
    'technology_notice_59': 'popup',
    'technology_notice_76': 'popup',
    'crowded_map': 'map',
    'veteran_unit': 'map',
    'dimmed_map': 'fade',
    'dimmed_idle_map': 'fade',
    'newspaper_discovery': 'continue',
    'newspaper_government': 'continue',
    'newspaper_partial': 'unknown',  # controller observes briefly for completed rendering
    'quiz_success': 'continue',
    'conversation': 'diplomacy',
    'conversation_china': 'diplomacy',
    'conversation_egypt': 'diplomacy',
    'conversation_greek': 'diplomacy',
    'conversation_mongol': 'diplomacy',
    'diplomacy_ack': 'diplomacy',
    'tribute': 'diplomacy',
    'government': 'government',
    'government_window': 'invalid_capture',  # raw window incl. title bar, not client pixels
    'government_idle': 'government',
    'production': 'production',
    'production_one_turn': 'production',
    'production_small': 'production',
    'production_obscured_first_row': 'production',
}


def recognize(frame):
    if scene_recognition.ending(frame):
        return 'defeat'
    if frame.is_dimmed_map() and not frame.is_map_view():
        return 'fade'
    if frame.img.getbbox() is None:
        return 'black'  # controller waits at most five seconds, without input
    if frame.is_diplomacy():
        return 'diplomacy'
    if frame.emissary_prompt():
        return 'emissary'
    if menus.read_government_menu(frame):
        return 'government'
    if menus.read_science_menu(frame):
        return 'science'
    if production.read_menu(frame):
        return 'production'
    if frame.continue_prompt():
        return 'continue'
    if frame.is_map_view():
        return 'popup' if frame.has_popup() else 'map'
    if frame.is_city_screen():
        return 'city'
    if frame.is_bordered_page():
        return 'bordered_page'
    return 'unknown'


def replay(fixtures):
    results = []
    for name, expected in CASES.items():
        with Image.open(Path(fixtures) / (name + '.png')) as image:
            # Never stretch a raw desktop/window capture into game pixels.
            actual = ('invalid_capture' if image.width * 200 != image.height * 320 else
                      recognize(Frame(image.convert('RGB').resize((320, 200), 0))))
        results.append(dict(screen=name, expected=expected, actual=actual, passed=actual == expected))
    for name, image, expected in (
        ('black_without_context', Image.new('RGB', (320, 200)), 'black'),
        ('unrecognised_plain_screen', Image.new('RGB', (320, 200), 'purple'), 'unknown'),
    ):
        actual = recognize(Frame(image))
        results.append(dict(screen=name, expected=expected, actual=actual, passed=actual == expected))
    return dict(passed=all(row['passed'] for row in results), cases=results,
                limits='Static recognition only. Controller tests check actions and fade sequencing; live testing remains necessary.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures', type=Path, default=Path(__file__).parent / 'tests/fixtures')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = replay(args.fixtures)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    for row in result['cases']:
        print(f"{'PASS' if row['passed'] else 'FAIL'} {row['screen']}: {row['actual']} (expected {row['expected']})")
    raise SystemExit(0 if result['passed'] else 1)
