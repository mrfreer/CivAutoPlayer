"""Authoritative, save-relative turn accounting for the verified DOS layout."""
VERSION='native_game_turn_counter_v1'


def year_at(turn):
    if type(turn) is not int or turn<0:raise ValueError('invalid_native_turn')
    if turn<=250:year=-4000+20*turn
    elif turn<=300:year=1000+10*(turn-250)
    elif turn<=350:year=1500+5*(turn-300)
    elif turn<=400:year=1750+2*(turn-350)
    else:year=1850+turn-400
    return 1 if year==0 else year  # Civ stores 1 AD for the turn at the era crossing.


def label(year):return f'{abs(year)} BC' if year<0 else f'{year} AD'


class Clock:
    """len() preserves the controller's legacy one-based turn API.

    The value is elapsed native turns plus one, not the number of snapshots
    or OCR dates seen. Missing intermediate states are never fabricated.
    """
    def __init__(self):
        self.origin=None;self.current=None;self.observations=0;self.skipped=0

    def __len__(self):return 0 if self.origin is None else self.current-self.origin+1

    @property
    def elapsed(self):return max(0,len(self)-1)

    def observe(self,turn,year):
        if type(turn) is not int or type(year) is not int or year_at(turn)!=year:
            raise ValueError('invalid_native_clock')
        if self.current is not None and turn<self.current:raise ValueError('native_clock_regressed')
        before=self.current
        if self.origin is None:self.origin=turn
        delta=0 if before is None else turn-before
        if before is None or delta:
            self.observations+=1;self.skipped+=max(0,delta-1)
        self.current=turn
        return dict(initial=before is None,advanced=delta>0,delta=delta,**self.evidence())

    def evidence(self):
        return dict(version=VERSION,origin_native_turn=self.origin,native_turn=self.current,
            elapsed_turns=self.elapsed,turn_number=len(self),observed_native_turns=self.observations,
            skipped_native_turns=self.skipped,
            native_year=None if self.current is None else year_at(self.current))
