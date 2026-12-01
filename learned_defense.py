"""Frozen city-loss prediction in shadow mode. Never sends game input."""
import hashlib,json,math
from pathlib import Path
import city_danger_data as data
from learned_defense_data import VERSION as LABEL_VERSION

VERSION='learned_city_defense_shadow_v1'

class Advisor:
    def __init__(self,path):
        raw=Path(path).read_bytes();model=json.loads(raw)
        if (model.get('kind')!='city_capture_logistic_regression' or model.get('schema_version')!=1
                or model.get('horizon')!=10 or model.get('observation_mode')!=data.OBSERVATION_MODE
                or model.get('label_accounting')!=LABEL_VERSION):raise ValueError('Incompatible defense model')
        names=model.get('feature_names')
        if names not in (data.OWN_FEATURES,data.TACTICAL_FEATURES):raise ValueError('Unknown defense features')
        arrays=[model.get(k,[]) for k in ('mean','scale','coefficients')]
        if any(len(a)!=len(names) for a in arrays):raise ValueError('Invalid defense dimensions')
        values=[v for a in arrays for v in a]+[model.get('intercept'),model.get('threshold')]
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in values):raise ValueError('Nonfinite defense parameters')
        if any(v<=0 for v in model['scale']) or not 0<=model['threshold']<=1:raise ValueError('Invalid defense scaling/threshold')
        self.model=model;self.digest=hashlib.sha256(raw).hexdigest();self.last_native=None

    def identity(self):
        return dict(policy=VERSION,model_sha256=self.digest,mode='shadow',horizon=10,
                    feature_set=self.model['feature_set'],label_accounting=LABEL_VERSION,
                    scores_are_calibrated_probabilities=False,changes_game_actions=False)

    def score(self,observation):
        model=self.model;predictions=[]
        for city in observation['cities']:
            features,baseline=data.features(observation,city)
            if not all(k in features for k in model['feature_names']):
                predictions.append(dict(city_key=list(data.key(city)),city=city['name'],available=False,reason='missing_features'));continue
            values=[features[k] for k in model['feature_names']]
            if any(type(v) not in (int,float) or not math.isfinite(v) for v in values):
                predictions.append(dict(city_key=list(data.key(city)),city=city['name'],available=False,reason='invalid_features'));continue
            z=model['intercept']+sum(w*(x-m)/s for x,w,m,s in zip(values,model['coefficients'],model['mean'],model['scale']))
            score=1/(1+math.exp(-max(-35,min(35,z))))
            predictions.append(dict(city_key=list(data.key(city)),city=city['name'],available=True,
                score=score,alert=score>=model['threshold'],threshold=model['threshold'],three_square_alert=baseline,
                defenders=features['defenders'],features=features))
        return sorted(predictions,key=lambda r:(not r['available'],-r.get('score',0),r['city_key']))

    def observe(self,observation):
        native=observation.get('native_turn');clock=observation.get('clock',{})
        if type(native) is not int or clock.get('native_turn')!=native:return None
        if self.last_native is not None and native<=self.last_native:return None
        predictions=self.score(observation);self.last_native=native
        return dict(native_turn=native,elapsed_turns=clock.get('elapsed_turns'),model_sha256=self.digest,
            mode='shadow',changes_game_actions=False,predictions=predictions)
