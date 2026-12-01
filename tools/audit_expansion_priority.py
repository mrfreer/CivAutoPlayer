"""Replay recorded production contexts without operating or uploading a game."""
import ast
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import production
import expansion_policy


def audit():
    receipt = json.loads((ROOT / 'build/fresh-two-city-results.json').read_text())
    rows = []
    for attempt in receipt['attempts']:
        context = None
        for line in (Path(attempt['episode']).parents[1] / 'bot.log').read_text().splitlines():
            match = re.search(r'  (.+): (\{.*\})$', line)
            if match:
                context = (match[1], ast.literal_eval(match[2]))
                continue
            match = re.search(r'  (.+): build (.*?)   \(options: (.*)\)$', line)
            if not match or context is None or context[0] != match[1]:
                continue
            names = match[3].split(', ')
            pick = production.choose_by_rules(names, context[1])
            rows.append(dict(attempt=attempt['attempt'], city=match[1],
                context=context[1], options=names, recorded=match[2], candidate=pick))
            context = None
    result = dict(policy=expansion_policy.VERSION, contexts=len(rows),
        changed=sum(r['recorded'] != r['candidate'] for r in rows), rows=rows,
        limitation='Offline decisions only: different choices change future states; no city-count benefit measured.')
    (ROOT / 'build/expansion-priority-v2-replay.json').write_text(json.dumps(result, indent=2))
    print(json.dumps({k: v for k, v in result.items() if k != 'rows'}))
    for row in rows:
        if row['candidate'] != row['recorded']:
            print(row['attempt'], row['city'], row['recorded'], '->', row['candidate'])


if __name__ == '__main__':
    audit()
