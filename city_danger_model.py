"""Train a small logistic city-capture predictor from scratch, offline only."""
import argparse
import hashlib
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import random

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import numpy as np

import city_danger_data as data
from experiments import utc_now, write_json


def split_games(rows, seed=42):
    games=defaultdict(list)
    for row in rows:
        games[row['game_id']].append(row)
    rng=random.Random(seed)
    positive, negative, reserved=[],[],[]
    for game, items in sorted(games.items()):
        if any(r['declared_split']=='eval' for r in items):
            reserved.append(game)
        elif any(r['label_capture_within_horizon'] for r in items):
            positive.append(game)
        else:
            negative.append(game)
    rng.shuffle(positive)
    rng.shuffle(negative)
    split={'train':[], 'validation':[], 'test':reserved}
    if len(positive)>=3:
        split['train'] += positive[:-2]
        split['validation'].append(positive[-2])
        split['test'].append(positive[-1])
    elif len(positive)==2:
        split['train'].append(positive[0]); split['test'].append(positive[1])
    else:
        split['train'] += positive
    for i, game in enumerate(negative):
        target='test' if i%7==5 else 'validation' if i%7==6 else 'train'
        split[target].append(game)
    return split


def matrix(rows, names):
    return np.asarray([[r['features'][name] for name in names] for r in rows], dtype=float)


def fit(x, y, game_ids, *, epochs=1500, penalty=.01, rate=.05):
    """Training-only standardization, game balancing, then class balancing."""
    mean=x.mean(axis=0); scale=x.std(axis=0); scale[scale<1e-8]=1
    z=(x-mean)/scale
    z=np.column_stack([np.ones(len(z)),z])
    counts=Counter(game_ids)
    weights=np.asarray([1/counts[g] for g in game_ids])
    for label in (0,1):
        mask=y==label
        weights[mask] /= weights[mask].sum()
    weights /= weights.sum()
    coef=np.zeros(z.shape[1])
    losses=[]
    for epoch in range(epochs):
        logits=np.clip(z@coef,-35,35)
        p=1/(1+np.exp(-logits))
        regularizer=penalty*coef; regularizer[0]=0
        gradient=z.T@(weights*(p-y))+regularizer
        coef -= rate*gradient
        if epoch in (0,epochs-1):
            losses.append(float(np.sum(weights*(np.logaddexp(0,logits)-y*logits))+
                                penalty*np.sum(coef[1:]**2)/2))
    return dict(mean=mean.tolist(), scale=scale.tolist(), intercept=float(coef[0]),
                coefficients=coef[1:].tolist(), epochs=epochs, penalty=penalty,
                rate=rate, loss_initial=losses[0], loss_final=losses[-1],
                weighting='equal game mass, followed by equal class mass; scores are not calibrated probabilities')


def scores(model, rows):
    if not rows:
        return np.asarray([])
    x=matrix(rows,model['feature_names'])
    z=(x-np.asarray(model['mean']))/np.asarray(model['scale'])
    logits=np.clip(z@np.asarray(model['coefficients'])+model['intercept'],-35,35)
    return 1/(1+np.exp(-logits))


def predict(model, features):
    return float(scores(model,[{'features':features}])[0])


def metrics(y, p, threshold):
    y=np.asarray(y,dtype=int); p=np.asarray(p,dtype=float)
    if not len(y):
        return {'rows':0}
    pred=p>=threshold
    tp=int(np.sum(pred&(y==1))); fp=int(np.sum(pred&(y==0)))
    fn=int(np.sum(~pred&(y==1))); tn=int(np.sum(~pred&(y==0)))
    positives=int(y.sum()); negatives=len(y)-positives
    precision=tp/(tp+fp) if tp+fp else 0
    recall=tp/positives if positives else None
    f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0
    auc=ap=None
    if positives and negatives:
        a=p[y==1]; b=p[y==0]
        auc=float(sum(np.sum(value>b)+.5*np.sum(value==b) for value in a)/(len(a)*len(b)))
        order=np.argsort(-p,kind='stable'); sy=y[order]; sp=p[order]
        cumulative=np.cumsum(sy); ap=0.; last_recall=0.
        for i in range(len(sy)):
            if i+1==len(sy) or sp[i]!=sp[i+1]:
                rec=cumulative[i]/positives
                ap += (rec-last_recall)*cumulative[i]/(i+1)
                last_recall=rec
    return dict(rows=len(y), positive_windows=positives, negative_windows=negatives,
        tp=tp,fp=fp,fn=fn,tn=tn,precision=precision,recall=recall,f1=f1,
        false_positive_rate=fp/negatives if negatives else None,
        alert_fraction=float(pred.mean()), roc_auc=auc, average_precision=ap)


def choose_threshold(y, p):
    if len(set(y))<2:
        return .5,'fixed_0.5_no_two_class_validation'
    # Evaluate the same candidates and tie-breaks without recomputing AUC/AP
    # for every threshold. Those rank metrics do not depend on the threshold.
    y=np.asarray(y,dtype=int); p=np.asarray(p,dtype=float)
    order=np.argsort(p,kind='stable')
    sorted_p=p[order]
    cumulative=np.concatenate(([0],np.cumsum(y[order])))
    positives=int(y.sum())
    choices=[]
    for t in sorted(set(p.tolist()+[.5])):
        index=int(np.searchsorted(sorted_p,t,side='left'))
        tp=positives-int(cumulative[index]); predicted=len(y)-index
        fp=predicted-tp; fn=positives-tp
        f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0
        precision=tp/predicted if predicted else 0
        choices.append((f1,precision,float(t)))
    return max(choices)[2],'validation_f1_then_precision'


def evaluate(model, rows):
    y=[r['label_capture_within_horizon'] for r in rows]
    p=scores(model,rows)
    result=metrics(y,p,model['threshold'])
    events={r['capture_event_id'] for r in rows if r['capture_event_id']}
    hit={r['capture_event_id'] for r,s in zip(rows,p)
         if r['capture_event_id'] and s>=model['threshold']}
    result.update(capture_events=len(events), events_alerted=len(hit),
                  event_recall=len(hit)/len(events) if events else None,
                  games=len({r['game_id'] for r in rows}))
    result['always_no_alert']=metrics(y,np.zeros(len(y)),.5)
    comparable=[r for r in rows if r['three_square_alert'] is not None]
    if comparable:
        cy=[r['label_capture_within_horizon'] for r in comparable]
        result['three_square_comparison']={'available':True,
            'definition':'any decoded hostile attacker within three squares',
            'rule':metrics(cy,[r['three_square_alert'] for r in comparable],.5),
            'model_same_rows':metrics(cy,scores(model,comparable),model['threshold'])}
    else:
        result['three_square_comparison']={'available':False,'rows':0,
            'reason':'Historical recordings lack nearby-enemy telemetry; no fair comparison possible yet.'}
    return result


def markdown(report):
    lines=['# City-danger model: offline prototype','',
        '**Not deployed. Risk scores are not calibrated probabilities.**','',
        'Target: observed city capture within the next ten recorded turns. Unknown disappearances are censored.',
        f"Dataset: {report['dataset']['rows']} city/turn windows, "
        f"{report['dataset']['capture_events']} distinct captures, {report['dataset']['games']} games.",
        'Adjacent windows overlap; they are not independent capture examples.', '',
        f"Model: logistic regression trained from scratch, feature set `{report['feature_set']}`.",
        'Whole games are separated across training, validation and test. No random turn-row split.', '',
        '| Split | Games | Windows | Captures | Precision | Recall | False-positive rate | AP |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name in ('train','validation','test'):
        m=report['metrics'][name]
        def fmt(v): return 'unavailable' if v is None else f'{v:.3f}'
        lines.append(f"| {name} | {m.get('games',0)} | {m['rows']} | {m.get('capture_events',0)} | "
                     f"{fmt(m.get('precision'))} | {fmt(m.get('recall'))} | "
                     f"{fmt(m.get('false_positive_rate'))} | {fmt(m.get('average_precision'))} |")
    lines += ['', '## Limits and next evidence', '']
    lines += ['- '+warning for warning in report['limitations']]
    lines += ['', 'The three-square comparison is computed only when enemy telemetry exists for the same held-out rows.',
              'Older missing enemy observations are never treated as proof that no enemies were nearby.', '',
              'Detailed split IDs, data hashes, thresholds and confusion matrices are in training-report.json.',
              'The predictor has no connection to the bot decision path.']
    return '\n'.join(lines)+'\n'


def validate_split(rows, split):
    """Require a complete partition of whole games; honor reserved eval games."""
    if set(split) != {'train', 'validation', 'test'}:
        raise ValueError('Split must contain train, validation, and test')
    assigned = [game for ids in split.values() for game in ids]
    games = {r['game_id'] for r in rows}
    if len(assigned) != len(set(assigned)) or set(assigned) != games:
        raise ValueError('Split must assign every game exactly once')
    reserved = {r['game_id'] for r in rows if r['declared_split'] == 'eval'}
    if not reserved.issubset(set(split['test'])):
        raise ValueError('Declared eval games must remain in test')
    return split


def train(folder, feature_set='own', seed=42, split_file=None):
    folder=Path(folder)
    rows=[json.loads(line) for line in (folder/'city-turns.jsonl').read_text().splitlines()]
    manifest=json.loads((folder/'dataset-manifest.json').read_text())
    if hashlib.sha256((folder/'city-turns.jsonl').read_bytes()).hexdigest() != manifest['dataset_sha256']:
        raise ValueError('Dataset hash differs from its manifest; rebuild before training')
    names=data.OWN_FEATURES if feature_set=='own' else data.TACTICAL_FEATURES
    rows=[r for r in rows if all(name in r['features'] for name in names)]
    split_document = json.loads(Path(split_file).read_text()) if split_file else None
    split=validate_split(rows, split_document['split'] if split_document else split_games(rows,seed))
    subsets={name:[r for r in rows if r['game_id'] in ids] for name,ids in split.items()}
    training=subsets['train']
    if not training or len({r['label_capture_within_horizon'] for r in training})<2:
        raise ValueError('Insufficient two-class training data for this feature set; no model trained')
    y=np.asarray([r['label_capture_within_horizon'] for r in training],dtype=float)
    learned=fit(matrix(training,names),y,[r['game_id'] for r in training])
    model={**learned,'schema_version':1,'kind':'city_capture_logistic_regression',
        'trained_at':utc_now(),'feature_names':names,'feature_set':feature_set,
        'horizon':manifest['horizon'],'observation_mode':data.OBSERVATION_MODE,
        'label_accounting':manifest.get('label_accounting','legacy_observation_turns'),
        'dataset_sha256':manifest['dataset_sha256'],'seed':seed,
        'deployment_allowed':False,'training_games':split['train']}
    model['training_provenance'] = {'numpy_version':np.__version__,
        'source_sha256':{name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                         for name in ('city_danger_data.py','city_danger_model.py','experiments.py')}}
    if split_file:
        model['training_provenance']['split_sha256'] = hashlib.sha256(Path(split_file).read_bytes()).hexdigest()
    val=subsets['validation']
    threshold,method=choose_threshold([r['label_capture_within_horizon'] for r in val],scores(model,val))
    model.update(threshold=threshold,threshold_method=method)
    result={'schema_version':1,'created_at':utc_now(),'dataset':manifest,
        'feature_set':feature_set,'split':split,'threshold':threshold,
        'training_provenance':model['training_provenance'],
        'threshold_method':method,'metrics':{k:evaluate(model,v) for k,v in subsets.items()},
        'deployment_allowed':False,'limitations':[
            'Only a handful of distinct captures: scores/metrics are exploratory, not a reliability claim.',
            'Capture labels come from decoded ownership (structured telemetry or chronicle), not independent video review.',
            'Observation windows overlap; effective positive sample size is the number of captured cities/games.',
            'Defender counts use the existing hidden-unit cache and can be inaccurate.',
            'Historical own-feature models cannot be compared with the three-square rule without enemy telemetry.',
            'The data mixes older rule policies and code versions; this is not a controlled strategy experiment.',
            'This is supervised prediction, not reinforcement learning, and does not change game behavior.']}
    write_json(folder/'model.json',model)
    write_json(folder/'training-report.json',result)
    (folder/'REPORT.md').write_text(markdown(result),encoding='utf-8')
    with (folder/'heldout-predictions.jsonl').open('w',encoding='utf-8') as stream:
        for r,score in zip(subsets['test'],scores(model,subsets['test'])):
            stream.write(json.dumps({'game_id':r['game_id'],'city_key':r['city_key'],
                'turn':r['turn'],'label':r['label_capture_within_horizon'],
                'risk_score':float(score),'alert':bool(score>=threshold)})+'\n')
    return model,result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data',type=Path,default=Path('models/city-danger-v0'))
    ap.add_argument('--features',choices=['own','tactical'],default='own')
    ap.add_argument('--seed',type=int,default=42)
    ap.add_argument('--split-file',type=Path,help='frozen whole-game partition, including previous holdouts')
    args=ap.parse_args()
    model,result=train(args.data,args.features,args.seed,args.split_file)
    print('Trained offline logistic model. Test metrics:',json.dumps(result['metrics']['test']))
