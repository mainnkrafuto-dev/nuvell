"""Replay the reviewed January batch from its saved extraction, offline."""
import argparse
from pathlib import Path
from manual_catalog_apply import indexed, norm, read, write
from source_normalize import ABILITY, ABILITY_FIELDS, BATTLE, FORMS, RACE, SHOT, adapt

# GameWith detail article IDs, independently numbered terminal forms, and
# acquisition reviewed on each article's 入手方法 section.
BATCH = (
    (596019, (9613,), (9613,), 'パック（期間限定）'),
    (596029, (9614, 9615), (9615,), 'ドロップ（期間限定）'),
    (596031, (9616, 9617), (9617,), 'ドロップ（期間限定）'),
    (596030, (9618, 9619), (9619,), 'ドロップ（期間限定）'),
    (596033, (9620,), (9620,), 'イベント報酬（期間限定）'),
    (597250, (9632, 9633, 9634), (9633, 9634), 'ガチャ（限定）'),
)

def checked_batch(report):
    bw = indexed(report['extracted']['bwiki'])
    gw = report['extracted']['gamewith']
    tabs = {frozenset(g['dexNos']) for g in report['formGroups'] if g['method'] == 'explicit_form_tabs'}
    rows, links = [], []
    for article, numbers, terminals, acquisition in BATCH:
        source = f'https://xn--eckwa2aa3a9c8j8bve9d.gamewith.jp/article/show/{article}'
        article_rows = [r for r in gw if r['source_url'] == source]
        if len(article_rows) != len(numbers):
            raise ValueError(f'Unexpected form count for {article}')
        if len(numbers) > 1:
            required_tabs = numbers[:2] if article == 597250 else numbers
            if frozenset(required_tabs) not in tabs:
                raise ValueError(f'Form relationship unavailable for {article}')
            links.append({'dexNo': numbers[0], 'recognitionTargets': list(terminals),
                          'mappingDecision': 'single_target_review' if len(terminals) == 1 else 'choose_target_review'})
        for n in numbers:
            a = bw[n]
            form = FORMS[a['formation']]
            matches = [g for g in article_rows if g['formation'] == form and norm(g['name_ja']) == norm(a['name_ja'])]
            if len(matches) != 1:
                raise ValueError(f'Unverified exact name/form for {n}')
            g = matches[0]
            if n in terminals and g.get('iconEvidence', {}).get('dexNo') != n:
                raise ValueError(f'Independent dex number unavailable for {n}')
            normalized = adapt('gamewith', g)
            if g.get('battleType') in ('超バランス', '超パワー', '超スピード', '超砲撃'):
                normalized['battleType'] = g['battleType']
            for key, mapping in (('race', RACE), ('shot', SHOT), ('battleType', BATTLE)):
                if a.get(key) in mapping and normalized[key] != mapping[a[key]]:
                    raise ValueError(f'Conflicting {key} for {n}')
            if normalized['rarity'] != a['rarity'] or (a.get('element') and a['element'] != normalized['element']):
                raise ValueError(f'Conflicting rarity or element for {n}')
            fields = {k: ['gamewith'] for k in ('element', 'race', 'shot', 'battleType')}
            fields.update(name=['bwiki','gamewith'], formation=['bwiki','gamewith'], rarity=['bwiki','gamewith'],
                          dexNo=['bwiki','gamewith'] if n in terminals else ['bwiki'])
            for group in ('stats','statsWithTasu','statsWithGauge','skillFacts'):
                for label in normalized.get(group, {}):
                    fields[f'{group}.{label}'] = ['gamewith']
            ability_rows = normalized.setdefault('abilityRows', {})
            for key, values in g.get('abilities', {}).items():
                label = ABILITY_FIELDS[key]
                names = [ABILITY.get(value, value) for value in values]
                ability_rows[label] = [{'label': label, 'text': ' / '.join(names), 'abilities': names,
                                        'subtexts': [], 'lines': []}] if names else []
                fields[f'abilityRows.{label}'] = ['gamewith']
            fields['pageMetadata.入手方法'] = ['gamewith']
            rows.append({**normalized, 'dexNo':n, 'source_url':a['source_url'],
                         'sourceEvidence':{'bwiki':a['source_url'], 'gamewith':source}, 'fieldSources':fields,
                         'identityVerification':'reviewed_january_form',
                         'reviewedSourceFields':{'identity': 'number_and_name' if n in terminals else 'explicit_pre_form',
                                                 'acquisition': source},
                         'pageMetadata':{'入手方法':[acquisition]},
                         'status':'staged','publishable':False,'issues':['local icon not verified']})
    return {'characters': rows}, {'relationshipIssues': [], 'candidateReview': links}

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--extraction', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args=p.parse_args()
    merged,bridge=checked_batch(read(args.extraction))
    write(args.output/'merged.json',merged)
    write(args.output/'bridge.json',bridge)
