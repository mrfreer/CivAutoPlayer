"""Time-bound acknowledgements for announcements with delayed input readiness."""
class Announcement:
    def __init__(self,signature,now):
        self.signature=signature;self.started=now;self.sent=0

    def action(self,signature,now):
        # Another civilization's notice is a distinct message, not animation.
        if signature!=self.signature:
            self.__init__(signature,now)
        elapsed=now-self.started
        if elapsed>=12:return 'stop'
        if self.sent==0:self.sent=1;return 'space'
        if self.sent==1 and elapsed>=4:self.sent=2;return 'enter'
        return 'wait'
