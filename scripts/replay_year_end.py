"""Reapply the reviewed year-end release facts to a staged catalog."""
import argparse
import re
from pathlib import Path

from manual_catalog_apply import read, write
from source_normalize import ABILITY, ABILITY_FIELDS

def stage(source):
    rows, links = [], []
    for fact in source:
        n = fact['n']
        stats = fact['stats']
        attributes = ('element', 'shot', 'race', 'battleType')
        fields = {k: ['gamewith'] for k in attributes}
        fields['dexNo'] = ['bwiki', 'gamewith'] if n != 9627 else ['bwiki']
        fields.update(name=['bwiki','gamewith'],formation=['bwiki','gamewith'],rarity=['bwiki','gamewith'])
        total = {key:stats[key] for key in ('hp','attack','speed')}
        if not all(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',v) for v in total.values()):
            raise ValueError(f'Invalid stats for {n}')
        fields[f"statsWithTasu.{stats['level']}"] = ['gamewith']
        ability_rows = {}
        for key, values in fact['abilities'].items():
            label = ABILITY_FIELDS[key]
            if key in ('shot','assist'):
                names = []
                description = ' / '.join(values)
            else:
                names = [ABILITY.get(a,a) for a in values]
                description = ' / '.join(names)
            ability_rows[label] = [{'label':label,'text':description,'abilities':names,
                                    'subtexts':[],'lines':[]}]
            fields[f'abilityRows.{label}'] = ['gamewith']
        metadata={'入手方法':[fact['acq']]}
        if n==9641: metadata['初降臨予定']=['2027-01-02 19:00 JST']
        fields['pageMetadata.入手方法']=['gamewith']
        skill = {}
        if fact['ss'].get('name') and fact['ss'].get('turns'):
            skill['ss']=fact['ss'];fields['skillFacts.ss']=['gamewith']
        if fact['friendships']:
            skill['friendships']=fact['friendships'];fields['skillFacts.friendships']=['gamewith']
        rows.append({'dexNo':n, 'name':fact['name'], 'formation':fact['form'], 'rarity':6,
                     **{k:fact[k] for k in attributes}, 'source_url':fact['bw'],
                     'sourceEvidence':{'bwiki':fact['bw'],'gamewith':fact['gw']},
                     'fieldSources':fields, 'identityVerification':'reviewed_year_end_form',
                     'reviewedSourceFields':{'identity':'number_and_name' if n!=9627 else 'bwiki_number_and_exact_form',
                                             'acquisition':fact['gw']},
                     'statsWithTasu':{stats['level']:total},'abilityRows':ability_rows,'skillFacts':skill,
                     'pageMetadata':metadata,'status':'staged','publishable':False,
                     'issues':['local icon not verified']})
        links.append({'dexNo':n,'displayName':fact['display'],'prior':fact['prior'],'artOf':fact['artOf']})
    return {'characters':rows},{'relationshipIssues':[], 'candidateReview':[], 'reviewedCatalogEntries':links}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--facts', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args=parser.parse_args()
    merged,bridge=stage(read(args.facts))
    write(args.output/'merged.json',merged)
    write(args.output/'bridge.json',bridge)
