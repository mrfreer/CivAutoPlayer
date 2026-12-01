"""Experimental helpers; not imported by the production controller."""
from collections import OrderedDict
from contextlib import contextmanager


class CacheMismatch(AssertionError):
    """A cached OCR result disagreed with the current original scanner."""


class PanelCache:
    """Exact panel pixels + exact OCR dictionary, never cache unknown text.

    This caches text only. It cannot authorize a unit identity or a command.
    Always return a copy so callers cannot mutate subsequent reads.
    """
    def __init__(self,capacity=128):
        self.capacity=capacity;self.data=OrderedDict();self.hits=0;self.misses=0

    def read(self,frame,original,glyphs):
        def key():
            return (frame.img.crop((2,99,78,163)).tobytes(),tuple(sorted(glyphs.items())))
        before=key()
        if before in self.data:
            self.hits+=1;self.data.move_to_end(before)
            return list(self.data[before])
        self.misses+=1;lines=original(frame)
        if not any('?' in line for line in lines):
            self.data[key()]=tuple(lines)
            while len(self.data)>self.capacity:self.data.popitem(last=False)
        return lines


class EndTurnCache:
    """Exact-region cache for Frame.end_of_turn's read-only OCR result."""
    def __init__(self,capacity=128):
        self.capacity=capacity;self.data=OrderedDict();self.hits=0;self.misses=0

    def read(self,frame,original,glyphs):
        key=(frame.img.crop((2,118,78,158)).tobytes(),tuple(sorted(glyphs.items())))
        if key in self.data:
            self.hits+=1;self.data.move_to_end(key);return self.data[key]
        self.misses+=1;value=original(frame);self.data[key]=value
        while len(self.data)>self.capacity:self.data.popitem(last=False)
        return value


class MenuRowsCache:
    """Cache only the deterministic, learn=False menu row scanner."""
    def __init__(self,capacity=16,verify=False):
        if type(capacity) is not int or capacity<1:raise ValueError('Cache capacity must be positive')
        self.capacity=capacity;self.data=OrderedDict();self.hits=0;self.misses=0
        self.verify=verify;self.checks=0;self.mismatches=0;self.delegated=0

    @staticmethod
    def copy(rows):return [(y,list(chars),text) for y,chars,text in rows]

    def read(self,frame,original,glyphs,x0=0,x1=320,y0=8,y1=200,ink=(0,0,0)):
        import ocr
        image=getattr(frame,'img',None)
        if (image is None or image.mode!='RGB' or any(type(v) is not int for v in (x0,x1,y0,y1))
                or type(ink) is not tuple or len(ink)!=3 or any(type(v) is not int for v in ink)
                or not (0<=x0<x1<=image.width and 0<=y0<y1<=image.height)):
            self.delegated+=1
            return original(frame,x0=x0,x1=x1,y0=y0,y1=y1,ink=ink)
        key=(original,ocr.read_chars,ocr.segment,ocr.LINE_H,x0,x1,y0,y1,ink,
             image.crop((x0,y0,x1,y1)).tobytes(),tuple(sorted(glyphs.items())))
        if key in self.data:
            self.hits+=1;self.data.move_to_end(key)
            if self.verify:
                expected=original(frame,x0=x0,x1=x1,y0=y0,y1=y1,ink=ink)
                self.checks+=1
                if expected!=self.data[key]:
                    self.mismatches+=1;raise CacheMismatch('Menu row cache disagreed with original scanner')
            return self.copy(self.data[key])
        self.misses+=1;rows=original(frame,x0=x0,x1=x1,y0=y0,y1=y1,ink=ink)
        self.data[key]=self.copy(rows)
        while len(self.data)>self.capacity:self.data.popitem(last=False)
        return rows

    def stats(self):
        return dict(hits=self.hits,misses=self.misses,verified_hits=self.checks,
                    mismatches=self.mismatches,delegated=self.delegated,entries=len(self.data))


@contextmanager
def cached_menu_rows(verify=False):
    """Install only for an explicit test; restore even on failure."""
    import menus,ocr
    original=menus.rows;cache=MenuRowsCache(verify=verify)
    def rows(frame,x0=0,x1=320,y0=8,y1=200,ink=menus.INK):
        return cache.read(frame,original,ocr._glyphs,x0,x1,y0,y1,ink)
    menus.rows=rows
    try:yield cache
    finally:menus.rows=original


class InspectionBudget:
    """Offline scheduling proposal: urgent work bypasses a routine budget."""
    def __init__(self,per_turn=1,max_delay=3):
        self.per_turn=per_turn;self.max_delay=max_delay;self.pending={}

    def add(self,city,turn,urgent=False):
        old=self.pending.get(city)
        self.pending[city]=(min(turn,old[0]) if old else turn,urgent or bool(old and old[1]))

    def take(self,turn):
        urgent=[c for c,(t,u) in self.pending.items() if u or turn-t>=self.max_delay]
        routine=sorted((t,c) for c,(t,u) in self.pending.items() if c not in urgent)
        selected=urgent+[c for _,c in routine[:self.per_turn]]
        return [(c,*self.pending.pop(c)) for c in selected]


def staged_plan(candidates,screen_starts,medium_starts,final_starts):
    """Pre-register fixed disjoint final starts; results cannot select these."""
    groups=[set(screen_starts),set(medium_starts),set(final_starts)]
    if any(groups[i]&groups[j] for i in range(3) for j in range(i)):
        raise ValueError('Final and screening samples must be disjoint')
    if not all(groups):raise ValueError('Each stage needs a sample')
    return dict(candidates=list(candidates),stages=[
        dict(name='screen',starts=list(screen_starts),native_turns=10,eligible='all candidates'),
        dict(name='medium',starts=list(medium_starts),native_turns=50,eligible='screen survivors'),
        dict(name='final',starts=list(final_starts),native_turns=200,eligible='preselected finalists',
             allocation='fixed before any final outcomes',retain_censored=True)],
        limits='Budget protocol only; no measured improvement or automatic candidate selection.')
