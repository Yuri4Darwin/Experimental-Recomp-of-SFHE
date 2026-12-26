"""Forward desktop pointer input to Main and the original Starling display tree."""
import struct

class Pointer:
    def __init__(self,a,main):
        self.air=a
        self.main=main
        self.offline=None
        self.down=0
        self.point=a._display("flash.geom.Point")

    def hit(self,x,y):
        a=self.air
        struct.pack_into('<2d',a.m,self.point+16,x,y)
        target=a.call(185,self.main,self.point,1)
        while target and target!=self.main:
            if a.obj[target][0]=='Button':
                return target if a.get(target,'mEnabled') else 0
            target=a.get(target,'mParent')
        return 0

    def send(self,kind,x,y):
        if kind not in (207,208,209):raise ValueError('pointer event')
        a=self.air
        if kind==207:self.down=self.hit(x,y)
        a.call(kind,self.main,1,x,y)
        if kind==208:
            pressed,self.down=self.down,0
            if pressed and self.hit(x,y)==pressed:
                # These actions require unavailable web views or URL requests.
                name=a.get(pressed,'mName')
                if name and a.string(name) in ('news','games','gift','facebook','twitter','gamecenter'):
                    if self.offline:self.offline(a.string(name))
                    return
                a.call(29,pressed,a.constants[687],1,1)
