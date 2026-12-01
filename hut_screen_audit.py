"""Opt-in, bounded recording of the exact frames passed to hut detection."""
import hashlib
import os

def record(bot,frame,origin,offset,detected):
    if os.environ.get('CIV_HUT_SCREEN_AUDIT')!='1' or not getattr(bot,'recorder',None):return
    digest=hashlib.sha256(frame.img.tobytes()).hexdigest()
    seen=getattr(bot,'hut_audit_seen',set())
    if digest in seen or len(seen)>=400:return
    seen.add(digest);bot.hut_audit_seen=seen
    folder=bot.recorder.directory/'hut-screen-audit';folder.mkdir(exist_ok=True)
    path=folder/f'{len(seen):04d}.png';frame.img.save(path)
    bot.recorder.event('hut_detector_frame',screenshot=str(path),origin=origin,offset=offset,
        unit_id=getattr(bot,'moving_unit_id',None),turn=len(bot.turns_seen),
        detected_world=sorted(detected),image_sha256=digest,recording_limit=400)
