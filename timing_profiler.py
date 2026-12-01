"""Opt-in wall-time accounting with exclusive categories and inclusive calls.

Instrumentation never skips work or changes controller decisions. Use one
profiler per thread; overlapping worker processes must have separate files.
"""
from collections import defaultdict
from contextlib import contextmanager
from functools import wraps
import time
import os
import sys


class Profiler:
    def __init__(self, clock=time.perf_counter):
        self.clock=clock
        self.stack=[]
        self.rows=defaultdict(lambda:dict(calls=0,inclusive_seconds=0.,exclusive_seconds=0.))
        self.phase='startup'

    @contextmanager
    def scope(self, category, name):
        frame=dict(start=self.clock(),children=0.,key=(self.phase,category,name))
        self.stack.append(frame)
        try:
            yield
        finally:
            duration=max(0.,self.clock()-frame['start'])
            assert self.stack.pop() is frame
            if self.stack:self.stack[-1]['children']+=duration
            row=self.rows[frame['key']];row['calls']+=1
            row['inclusive_seconds']+=duration
            row['exclusive_seconds']+=max(0.,duration-frame['children'])

    def wrap(self, original, category, name):
        @wraps(original)
        def call(*args,**kwargs):
            label=name
            if category in ('sleep','ocr'):
                caller=sys._getframe(1)
                label+=(' <- '+os.path.basename(caller.f_code.co_filename)+':'+
                        str(caller.f_lineno)+' '+caller.f_code.co_name)
            with self.scope(category,label):return original(*args,**kwargs)
        return call

    def report(self):
        categories=defaultdict(float);phases=defaultdict(lambda:defaultdict(float));calls=[]
        for (phase,category,name),row in sorted(self.rows.items()):
            categories[category]+=row['exclusive_seconds']
            phases[phase][category]+=row['exclusive_seconds']
            calls.append(dict(phase=phase,category=category,name=name,**row))
        total=sum(categories.values())
        return dict(accounted_seconds=total,
                    exclusive_categories=dict(sorted(categories.items(),key=lambda p:-p[1])),
                    phases={k:dict(v) for k,v in phases.items()},calls=calls,
                    limits='Category exclusive wall times partition the instrumented main scope; '
                           'inclusive call times overlap and must not be added. '
                           'Scheduling delays and profiler overhead are included. This is not CPU time.')


@contextmanager
def instrument(profiler):
    """Temporary hooks for a single source-executed diagnostic bot."""
    import civbot,winio,ocr,gamestate,terrain,experiments
    patches=[]
    def hook(owner,name,category):
        original=getattr(owner,name)
        setattr(owner,name,profiler.wrap(original,category,owner.__name__+'.'+name))
        patches.append((owner,name,original))
    try:
        for owner,names,category in (
            (winio,('capture',),'capture'),
            (ocr,('read_line','read_chars','resolve'),'ocr'),
            (gamestate,('read',),'memory'),
            (gamestate.GameState,('snapshot',),'memory'),
            (gamestate.Snapshot,('units','cities','techs','unit_type'),'memory'),
            (terrain,('read_map',),'memory'),
            (civbot.Bot,('military_plan','settler_plan','refresh_campaign','defend_cities'),'planning'),
            (civbot.Bot,('choose_production','game_menu','select_item','open_city'),'menus'),
            (civbot.Bot,('read_unit_selection','locate_active'),'identity'),
            (civbot.Bot,('snapshot',),'diagnostics'),
            (experiments.EpisodeRecorder,('event','observe'),'recording'),
            (winio,('key','click','type_text'),'input'),
            (time,('sleep',),'sleep'),
        ):
            for name in names:
                if hasattr(owner,name):hook(owner,name,category)
        original=civbot.Bot.step
        def step(bot,*args,**kwargs):
            previous=profiler.phase
            elapsed=getattr(getattr(bot,'game_clock',None),'elapsed',0)
            profiler.phase='play' if elapsed>0 else 'initial_management'
            try:
                with profiler.scope('controller_other','Bot.step'):return original(bot,*args,**kwargs)
            finally:profiler.phase=previous
        civbot.Bot.step=step;patches.append((civbot.Bot,'step',original))
        with profiler.scope('controller_other','main'):
            yield
    finally:
        for owner,name,original in reversed(patches):setattr(owner,name,original)
