"""Engineered local treaty-mechanism check, never a strategy-performance trial.

Copied-save edits are logged: reciprocal treaty words, plus optionally the
existing Catapult's coordinates for an adjacent fixture.
All subsequent game changes use ordinary keyboard orders; process RAM is read only.
The harness steers one existing Catapult to a known city and requests one attack,
independent of combat-strength screening, to test treaty confirmation itself.
"""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,struct,subprocess,sys,time,types
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.surprise_diagnostics import eligibility_report


def peace_fixture(original,diplomacy,me,rival):
    offset=original.find(diplomacy)
    if offset<0 or original.find(diplomacy,offset+1)>=0:
        raise ValueError('Diplomacy table must match the source save exactly once')
    changed=bytearray(original);patches=[]
    for a,b in ((me,rival),(rival,me)):
        at=offset+16*a+2*b
        before=struct.unpack_from('<H',changed,at)[0]
        after=(before|2)&~1
        struct.pack_into('<H',changed,at,after)
        patches.append(dict(offset=at,before=before,after=after,civ=a,other=b))
    return bytes(changed),patches


def stage_attacker(original,units,me,uid,position):
    offset=original.find(units)
    if offset<0 or original.find(units,offset+1)>=0:
        raise ValueError('Unit table must match source save exactly once')
    at=offset+(me*128+uid)*12
    if original[at+3]!=8:raise ValueError('Expected existing Catapult record')
    changed=bytearray(original);before=list(changed[at+1:at+3])
    changed[at+1:at+3]=bytes(position)
    return bytes(changed),dict(offset=at+1,before=before,after=list(position),
                              unit_id=uid,civ=me,purpose='diagnostic_adjacent_staging_only')


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--stage-adjacent',action='store_true');args=parser.parse_args()
    folder=ROOT/'build'/('surprise-mechanism-test-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
    folder.mkdir()
    os.environ.update(CIVBOT_BACKGROUND_WINDOW='1',SDL_VIDEODRIVER='windib',LOCALAPPDATA=str(folder/'appdata'))
    import civbot,winio,gamestate,terrain,navigation,surprise_attack,experiments
    package=Path(json.loads((ROOT/'build/city-name-fix-candidate.json').read_text())['folder'])
    survey=json.loads((ROOT/'build/surprise-scenario-survey-latest.json').read_text())
    frozen=gamestate.Snapshot((Path(survey['output'])/'start-02/snapshot.bin').read_bytes())
    source=ROOT/'comparisons/surprise-attack-city-name-fix-20261023T200050Z/starts/start-02'
    original=(source/'CIVIL0.SVE').read_bytes()
    fixture,patches=peace_fixture(original,frozen.field('diplomacy'),1,4)
    staging=None
    if args.stage_adjacent:
        world=terrain.WorldMap((Path(survey['output'])/'start-02/terrain.bin').read_bytes())
        occupied={(u['x'],u['y']) for u in frozen.units()}|{(c['x'],c['y']) for c in frozen.cities()}
        candidates=[(x,y) for y in range(32,35) for x in range(49,52)
                    if (x,y) not in occupied and world.is_land(x,y) and frozen.explored(1,x,y)]
        if not candidates:raise ValueError('No empty explored adjacent land tile')
        staging=candidates[0]
        fixture,patch=stage_attacker(fixture,frozen.field('units'),1,12,staging);patches.append(patch)
    seed=next(i for i in range(1000) if surprise_attack.Policy(i).update(1,1,{4},{4})[0]=={4})
    protocol=dict(kind='engineered_treaty_mechanism',training_allowed=False,strategy_performance_claim=False,
        source=str(source),source_sha256=hashlib.sha256(original).hexdigest(),stage_adjacent=args.stage_adjacent,staging=staging,
        fixture_sha256=hashlib.sha256(fixture).hexdigest(),save_edits=patches,
        unit_id=12,unit_type='Catapult',target=[50,33],rival=4,
        diagnostic_seed=seed,seed_selection='First integer seed authorizing rival 4 at turn 1; branch-coverage selection, not an unbiased sample.',
        chance=surprise_attack.CHANCE,turn_limit=6,seconds_per_arm=600,
        steering='Harness requests one attack to exercise UI; bypasses production/campaign combat screening.',
        source_code=experiments.code_fingerprint(ROOT))
    (folder/'protocol.json').write_text(json.dumps(protocol,indent=2))
    (folder/'TELEMETRY_LOCAL_ONLY').write_text('Engineered scenario. No upload, training, win-rate or strategy-performance claims.\n')
    pointer=ROOT/'build/surprise-mechanism-test-session.json'
    report=dict(output=str(folder),phase='running',protocol=protocol,arms=[])
    pointer.write_text(json.dumps(dict(output=str(folder),phase='running'),indent=2))
    for profile in ('army-aggressive','surprise-attack'):
        arm=folder/profile;arm.mkdir();civbot.LOG_DIR=str(arm/'diagnostics');Path(civbot.LOG_DIR).mkdir()
        game=arm/'game';shutil.copytree(package/'game',game)
        (game/'CIVIL0.SVE').write_bytes(fixture);shutil.copyfile(source/'CIVIL0.MAP',game/'CIVIL0.MAP')
        config=arm/'dosbox.conf';config.write_text((package/'dosbox-base.conf').read_text().split('[autoexec]')[0]+'\n[autoexec]\nmount c "'+str(game)+'"\nc:\nciv\n')
        process=None;recorder=None;status=dict(profile=profile,passed=False)
        try:
            startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=4
            with (arm/'dosbox.log').open('w') as log:
                process=subprocess.Popen([str(package/'dosbox/DOSBox.exe'),'-conf',str(config)],env=os.environ,startupinfo=startup,stdout=log,stderr=log)
            hwnd=None;deadline=time.monotonic()+30
            while hwnd is None and time.monotonic()<deadline:
                hwnd=winio.find_dosbox(process.pid);time.sleep(.2)
            if not hwnd:raise RuntimeError('Owned DOSBox missing')
            winio.TARGET_HWND=hwnd
            civ=civbot.start_saved_game(hwnd)
            if not civ:raise RuntimeError('Fixture load failed')
            recorder=experiments.EpisodeRecorder(arm/'episodes',dict(label='engineered-treaty-mechanism',split='diagnostic',training_allowed=False,bot_profile=profile,bot_random_seed=seed))
            bot=civbot.Bot(hwnd,max_turns=6,recorder=recorder);bot.me=bot.snap(max_age=0).civ_id(civ)
            bot.bot_profile=profile;bot.city_roads_policy='early';bot.experiment_variant='control'
            bot.status_file=None;bot.stop_file=str(folder/'STOP');bot.difficulty='scenario'
            bot.surprise_policy=surprise_attack.Policy(seed)
            s=bot.snap(max_age=0)
            (arm/'initial-snapshot.bin').write_bytes(s.raw)
            if bot.me!=1 or not s.diplomacy(1,4)['peace'] or not s.diplomacy(4,1)['peace']:
                raise RuntimeError('Live fixture failed reciprocal-peace verification')
            if args.stage_adjacent:
                u=next((u for u in s.units(1) if u['id']==12),None)
                status['staging_check']=dict(expected=staging,unit=u,land=terrain.read_map(bot.state).is_land(*staging))
                if (u is None or (u['x'],u['y'])!=staging
                        or not terrain.read_map(bot.state).is_land(*staging)):
                    raise RuntimeError('Live adjacent staging verification failed')
            status['initial_fingerprint']=__import__('paired_comparison').initial_fingerprint(s)
            status['initial_diplomacy_sha256']=hashlib.sha256(s.field('diplomacy')).hexdigest()
            status['initial_peace']={str(c):s.diplomacy(1,c) for c in range(1,8) if c!=1}
            status['initial_eligibility']=eligibility_report(s,1,terrain.dist)
            bot.grab().img.save(arm/'initial.png')
            # Isolate the mechanism: keep unrelated production and units out of the check.
            bot.empire_actions=lambda frame:False
            bot.settler_plan=lambda *a:['space']
            status['attack_requested']=False;status['treaty_prompt_seen']=False
            original_popup=bot.handle_popup
            def popup(self,frame):
                if surprise_attack.treaty_menu(frame) is not None:
                    status['treaty_prompt_seen']=True
                    frame.img.save(arm/'treaty-prompt.png')
                return original_popup(frame)
            bot.handle_popup=types.MethodType(popup,bot)
            audited=set()
            def plan(self,info,pos,cities,frame):
                if self.moving_unit_id!=12:return ['space']
                now=self.snap(max_age=0);turn=len(self.turns_seen)
                unit=next((u for u in now.units(1) if u['id']==12),None)
                if unit is None:return ['space']
                if turn not in audited:
                    audit=eligibility_report(now,1,terrain.dist)
                    recorder.event('surprise_eligibility_audit',turn=turn,**audit);audited.add(turn)
                self.campaign_hostiles(now,1)
                here=(unit['x'],unit['y']);target=(50,33)
                if status['attack_requested']:return ['space']
                world=terrain.read_map(self.state)
                if world is None:return ['space']
                edges=self.rejected_moves.edges(12,turn)
                step=navigation.next_step(world,here,target,self.route_blocks(now,1)-{target},blocked_edges=edges)
                if step is None:return ['space']
                if terrain.dist(here,target)==1:
                    status['attack_requested']=True
                    recorder.event('diagnostic_forced_attack_request',turn=turn,unit_id=12,target=target,
                        profile=profile,normal_combat_screening_bypassed=True)
                    frame.img.save(arm/'pre-attack.png')
                return [civbot.DIRS[step],'space']
            bot.military_plan=types.MethodType(plan,bot)
            deadline=time.monotonic()+600;stop=bot.should_stop
            def should_stop():
                if time.monotonic()>deadline:return True
                if status['treaty_prompt_seen']:
                    now=bot.snap(max_age=0);peace=now.diplomacy(1,4)['peace'] if now else None
                    if (profile=='surprise-attack' and peace is False) or (profile=='army-aggressive' and bot.treaty_block):
                        status['passed']=True;return True
                return stop()
            bot.should_stop=should_stop
            status['reason']=bot.run()
            final=bot.snap(max_age=0)
            status.update(final_relation=final.diplomacy(1,4),completed_turns=max(0,len(bot.turns_seen)-1),
                          final_unit=next((u for u in final.units(1) if u['id']==12),None))
            bot.grab().img.save(arm/'final.png')
            recorder.finish('diagnostic_mechanism_complete' if status['passed'] else status['reason'])
        except Exception as exc:
            status['error']=repr(exc)
        finally:
            if recorder is not None and not recorder.closed:recorder.finish('diagnostic_error')
            if process and process.poll() is None:process.terminate();process.wait(timeout=10)
            (arm/'result.json').write_text(json.dumps(status,indent=2))
            report['arms'].append(status)
            (folder/'report.json').write_text(json.dumps(report,indent=2))
            print(json.dumps(status),flush=True)
    report['phase']='complete' if all(a['passed'] for a in report['arms']) else 'needs_attention'
    report['initial_states_match']=len({a.get('initial_fingerprint') for a in report['arms']})==1
    (folder/'report.json').write_text(json.dumps(report,indent=2));pointer.write_text(json.dumps(dict(output=str(folder),phase=report['phase']),indent=2))


if __name__=='__main__':main()
