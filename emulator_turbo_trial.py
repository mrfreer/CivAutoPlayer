"""Diagnostic-only reversible CPU boost for an owned DOSBox instance."""
from contextlib import contextmanager
import re,time


def parse_cycles(title):
    match=re.search(r'(?:fixed\s+)?(\d+)\s+cycles',title,re.I)
    return int(match[1]) if match else None


class Turbo:
    def __init__(self,read_cycles,change,enabled=False,clock=time.perf_counter):
        self.read_cycles=read_cycles;self.change=change;self.enabled=enabled;self.clock=clock
        self.active=False;self.started=None;self.native=None;self.intervals=[]

    def begin(self,native):
        if self.started is not None:return
        if self.read_cycles()!=10000:raise RuntimeError('Unexpected baseline CPU cycles')
        self.started=self.clock();self.native=native
        if self.enabled:
            self.active=True
            self.change(1)
            if self.read_cycles()!=20000:raise RuntimeError('CPU boost was not verified')

    def finish(self,reason):
        if self.active:
            self.change(-1)
            if self.read_cycles()!=10000:raise RuntimeError('CPU restoration was not verified')
            self.active=False
        if self.started is not None:
            self.intervals.append(dict(seconds=self.clock()-self.started,reason=reason,native_turn=self.native,
                                       boosted=self.enabled,restored=True))
            self.started=None


@contextmanager
def trial(pid,enabled):
    import civbot,winio
    def hwnd():
        value=winio.find_dosbox(pid)
        if value is None or value!=winio.TARGET_HWND:raise RuntimeError('Owned DOSBox window changed')
        return value
    def cycles():
        return parse_cycles(winio.window_title(hwnd()))
    def change(direction):
        target=hwnd();before=cycles()
        def emulator_guard(value):
            if value!=target or hwnd()!=target:raise RuntimeError('Emulator target changed')
        # The emulator shortcut has its own strict ownership guard. The game's
        # ordinary native-turn/identity guard is restored before any game key.
        with winio.guard_inputs(emulator_guard):winio.key('f12' if direction>0 else 'f11',mods=['ctrl'])
        deadline=time.monotonic()+1
        while cycles()==before and time.monotonic()<deadline:time.sleep(.02)
    turbo=Turbo(cycles,change,enabled)
    press=civbot.Bot.press;sync=civbot.Bot.sync_game_clock
    def send(bot,key,*args,**kwargs):
        try:
            if turbo.started is not None:turbo.finish('before_next_game_input')
            if key=='enter':
                f=bot.grab()
                if f.is_map_view() and not f.has_popup() and f.end_of_turn() and not civbot.UnitInfo(f.panel_lines()).valid:
                    turbo.begin(bot.game_clock.current)
            return press(bot,key,*args,**kwargs)
        except RuntimeError as exc:
            raise civbot.BotStop('emulator_cycles_unverified') from exc
        except BaseException:
            turbo.finish('input_aborted');raise
    def clock(bot,*args,**kwargs):
        result=sync(bot,*args,**kwargs)
        if turbo.started is not None:
            try:
                if bot.game_clock.current!=turbo.native:turbo.finish('native_turn_changed')
                elif turbo.clock()-turbo.started>=3:turbo.finish('boost_time_budget')
            except RuntimeError as exc:raise civbot.BotStop('emulator_cycles_unverified') from exc
        return result
    civbot.Bot.press=send;civbot.Bot.sync_game_clock=clock
    try:yield turbo
    finally:
        civbot.Bot.press=press;civbot.Bot.sync_game_clock=sync
        if winio.find_dosbox(pid) is not None:turbo.finish('trial_exit')
