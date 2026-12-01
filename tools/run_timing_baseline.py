"""Local source profiler, isolated saved game, bounded native horizon."""
import argparse
from contextlib import nullcontext
from collections import Counter
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--position',choices=('early','late'),default='early')
    ap.add_argument('--turns',type=int,default=2)
    ap.add_argument('--max-seconds',type=int,default=600)
    ap.add_argument('--enemy-cycles',choices=('control','boost'))
    ap.add_argument('--panel-cache',choices=('control','cache','fullcache','rowscache'))
    ap.add_argument('--no-profiler',action='store_true',help='Uninstrumented wall-time validation')
    ap.add_argument('--verify-cache',action='store_true',help='Compare each menu cache hit to original; not a speed measurement')
    ap.add_argument('--seed',type=int,help='Bot tie-breaking seed; matched arms must use the same seed')
    ap.add_argument('--output',type=Path,help='New isolated run directory; never overwrite an earlier trial')
    ap.add_argument('--save',type=Path,help='Explicit SVE with MAP companion for held-out starts')
    args=ap.parse_args()
    if args.turns<1 or not 1<=args.max_seconds<=1200:raise ValueError('Invalid horizon')
    from launch_attacking_12hour import free_commit
    if free_commit()<2*1024**3:raise RuntimeError('Insufficient memory reserve')
    if args.enemy_cycles and args.panel_cache:raise ValueError('Test one change at a time')
    label=('enemy-cycles-'+args.enemy_cycles if args.enemy_cycles else
           'panel-cache-'+args.panel_cache if args.panel_cache else 'timing')
    if args.verify_cache and args.panel_cache!='rowscache':raise ValueError('Verification requires menu row cache')
    root=args.output.resolve() if args.output else ROOT/'comparisons'/(label+'-'+args.position+'-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    root.mkdir();os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(root/'appdata'),OPENBLAS_NUM_THREADS='1')
    import civbot,winio,ocr,batch,menus,paired_comparison as paired
    from timing_profiler import Profiler,instrument
    release=paired.read(ROOT/'build/roster-followthrough-candidate.json');package=Path(release['folder'])
    old=Path(paired.read(ROOT/'build/viewport-selection-comparison-latest.json')['output'])
    position=old/('position-01' if args.position=='early' else 'position-02')
    context=paired.read(position/'jobs/start-01-B/context.json')
    start=position/'starts/start-01'
    game=root/'game';paired.copy_game_assets(package/'game',game)
    for suffix in ('SVE','MAP'):
        source=args.save.with_suffix('.'+suffix) if args.save else start/f'CIVIL0.{suffix}'
        shutil.copyfile(source,game/f'CIVIL0.{suffix}')
    private=root/'appdata/CivAutoPlayer';private.mkdir(parents=True)
    shutil.copyfile(package/'comparison-glyphs.json',private/'glyphs.json')
    ocr.DATA_DIR=str(private);ocr.GLYPH_FILE=str(private/'glyphs.json');ocr.UNKNOWN_FILE=str(private/'unknown_glyphs.json')
    ocr._glyphs=json.loads((private/'glyphs.json').read_text());ocr._unknown={}
    context.update(game_dir=str(game),appdata=str(root/'appdata'),kind='diagnostic_replay',variant='control',rule=None,
                   bot_sha256=paired.digest(ROOT/'civbot.py'),glyphs_sha256=paired.digest(private/'glyphs.json'),
                   game_assets_sha256=hashlib.sha256(json.dumps(paired.game_hashes(game),sort_keys=True).encode()).hexdigest())
    context.update(save_sha256=paired.digest(game/'CIVIL0.SVE'),map_sha256=paired.digest(game/'CIVIL0.MAP'))
    if args.seed is not None:context['bot_seed']=args.seed
    paired.write(root/'context.json',context)
    (root/'TELEMETRY_LOCAL_ONLY').write_text('Timing diagnostic only; no uploads or training.\n')
    (root/'PROTOCOL.md').write_text('Source execution with temporary observational timing hooks. Saved start, private glyphs, ordinary controller input timing, no experimental quick selection, no rule changes. Category exclusive wall times partition main; inclusive function totals overlap. Startup/initial management separated from post-first-turn play. One short run cannot establish optimization benefit. Native horizon and active wall cap are independent.\n')
    hashes={p.name:paired.digest(p) for p in ROOT.glob('*.py')}
    status=dict(output=str(root),phase='starting',experiment=1,position=args.position,
                turns=args.turns,max_seconds=args.max_seconds,source_sha256=hashes,
                save_sha256=paired.digest(game/'CIVIL0.SVE'),map_sha256=paired.digest(game/'CIVIL0.MAP'),
                instrumentation='disabled' if args.no_profiler else 'exclusive_wall_time_v1',
                seed=context['bot_seed'],verify_cache=args.verify_cache,source_execution=True,local_only=True)
    latest=ROOT/'build'/((label if args.enemy_cycles or args.panel_cache else 'timing-baseline')+'-'+args.position+'-latest.json')
    def persist():
        paired.write(root/'session.json',status)
        if args.output is None:paired.write(latest,status)
    persist()
    config=root/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
    if args.enemy_cycles:
        config.write_text(config.read_text().replace('cycles=fixed 10000','cycles=fixed 10000\ncycleup=10000\ncycledown=10000'))
        status.update(experiment=2,enemy_cycles=args.enemy_cycles)
    process=None;original_stop=civbot.Bot.should_stop;deadline=None;original_run=civbot.Bot.run
    def run(bot):
        nonlocal deadline
        deadline=time.monotonic()+args.max_seconds
        return original_run(bot)
    civbot.Bot.run=run
    civbot.Bot.should_stop=lambda bot:bool(deadline and time.monotonic()>=deadline) or original_stop(bot)
    profiler=Profiler()
    original_panel=civbot.Frame.panel_lines
    original_end_turn=civbot.Frame.end_of_turn
    original_rows=menus.rows
    cache=None
    end_cache=None
    rows_cache=None
    if args.panel_cache:
        from speed_prototypes import PanelCache,EndTurnCache,MenuRowsCache
        cache=PanelCache();status.update(experiment=5,panel_cache=args.panel_cache)
        if args.panel_cache in ('cache','fullcache'):
            civbot.Frame.panel_lines=lambda frame:cache.read(frame,original_panel,ocr._glyphs)
        if args.panel_cache=='fullcache':
            end_cache=EndTurnCache()
            civbot.Frame.end_of_turn=lambda frame:end_cache.read(frame,original_end_turn,ocr._glyphs)
        if args.panel_cache=='rowscache':
            rows_cache=MenuRowsCache(verify=args.verify_cache)
            def read_rows(frame,x0=0,x1=320,y0=8,y1=200,ink=menus.INK):
                from speed_prototypes import CacheMismatch
                try:return rows_cache.read(frame,original_rows,ocr._glyphs,x0,x1,y0,y1,ink)
                except CacheMismatch as exc:raise civbot.BotStop('menu_cache_mismatch') from exc
            menus.rows=read_rows
    try:
        batch.set_awake(True)
        startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
        with (root/'dosbox.log').open('w') as log:
            process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],startupinfo=startup,stdout=log,stderr=log)
        limit=time.monotonic()+30
        while winio.find_dosbox(process.pid) is None and time.monotonic()<limit:time.sleep(.2)
        status.update(phase='running',dosbox_pid=process.pid);persist()
        sys.argv=[str(ROOT/'civbot.py'),'--dosbox-pid',str(process.pid),'--comparison-context',str(root/'context.json'),
                  '--turns',str(args.turns),'--no-wait','--runs-dir',str(root/'episodes'),'--difficulty','prince',
                  '--stop-file',str(root/'STOP'),'--status-file',str(root/'status.json'),'--label','exclusive-timing-baseline']
        main_started=time.perf_counter()
        if args.enemy_cycles:
            from emulator_turbo_trial import trial
            with trial(process.pid,args.enemy_cycles=='boost') as turbo:
                with (nullcontext() if args.no_profiler else instrument(profiler)):civbot.main()
            status['enemy_intervals']=turbo.intervals
        else:
            with (nullcontext() if args.no_profiler else instrument(profiler)):civbot.main()
        main_seconds=time.perf_counter()-main_started
        if cache is not None:status['cache_counts']=dict(hits=cache.hits,misses=cache.misses)
        if end_cache is not None:status['end_turn_cache_counts']=dict(hits=end_cache.hits,misses=end_cache.misses)
        if rows_cache is not None:status['menu_rows_cache_counts']=rows_cache.stats()
        summarypath=next((root/'episodes').glob('*/summary.json'));summary=paired.read(summarypath)
        counts=summary['counts'];timing=profiler.report()
        if args.no_profiler:timing.update(accounted_seconds=main_seconds,limits='Direct outer main wall timer; detailed profiler disabled.')
        paired.write(root/'timing.json',timing)
        status.update(phase='finished',reason=summary['reason'],completed_turns=summary.get('completed_turns'),
                      horizon_exact=summary.get('horizon_exact'),timing=timing,
                      control_errors=counts.get('control_error',0),
                      passed=summary['reason']=='turn_limit' and summary.get('horizon_exact') is True and not counts.get('control_error'),
                      finished=datetime.now(timezone.utc).isoformat());persist()
        print(json.dumps({k:v for k,v in status.items() if k not in ('source_sha256','timing')},indent=2))
        print(json.dumps(dict(categories=timing['exclusive_categories'],phases=timing['phases']),indent=2))
    except BaseException as exc:
        status.update(phase='needs_attention',error=repr(exc),timing=profiler.report());persist();raise
    finally:
        civbot.Frame.panel_lines=original_panel
        civbot.Frame.end_of_turn=original_end_turn
        menus.rows=original_rows
        if process and process.poll() is None:process.terminate();process.wait(timeout=10)
        batch.set_awake(False)


if __name__=='__main__':main()
