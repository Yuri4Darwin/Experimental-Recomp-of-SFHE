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

    def unavailable(self, button):
        a = self.air
        key = a.get(button, 'mName')
        name = a.string(key) if key else ''
        if name in ('news', 'games', 'gift', 'facebook', 'twitter', 'gamecenter'):
            return name
        if name == 'leaderboard':
            return 'gamecenter'
        if name == 'purchases':
            return 'shop'
        if name != 'buy':
            return None

        # The armory reuses Buy for local purchases, Play and external links.
        scene = a.get(button, 'mParent')
        while scene and scene != self.main:
            if a.obj[scene][0] == 'Scene_Armory':
                break
            scene = a.get(scene, 'mParent')
        if not scene or scene == self.main or a.get(scene, 'butBuy') != button:
            return None
        chain = a.get(scene, 'curChain')
        kind = a.string(a.get(chain, 'type'))
        if kind == 'shop':
            return 'shop'
        if kind in ('gun', 'char'):
            catalog = 'Stats_Guns' if kind == 'gun' else 'Stats_Chars'
            items = a.vectors[a.static(catalog, 'itemAr')]
            index = a.get(chain, 'selectNum')
            if 0 <= index < len(items) and a.string(a.get(items[index], 'id')) == 'soon':
                return 'soon'
        if kind == 'map' and a.string(a.static('Stats_Maps', 'title')) == 'Coming Soon!':
            return 'soon'
        return None

    def send(self,kind,x,y):
        if kind not in (207,208,209):raise ValueError('pointer event')
        a=self.air
        if kind==207:self.down=self.hit(x,y)
        a.call(kind,self.main,1,x,y)
        if kind==208:
            pressed,self.down=self.down,0
            if pressed and self.hit(x,y)==pressed:
                notice = self.unavailable(pressed)
                if notice:
                    if self.offline:
                        self.offline(notice)
                    return
                a.call(29,pressed,a.constants[687],1,1)
