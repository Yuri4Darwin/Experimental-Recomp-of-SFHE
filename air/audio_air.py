"""Own AVAudioPlayer handles on the preview thread."""
import ctypes as C
from pathlib import Path

class Audio:
    def __init__(self):
        self.lib=C.CDLL(str(Path(__file__).with_name('air_audio.dylib')))
        self.players={}
        self.started=0
        self.failed=0
        ptr=C.c_void_p
        for name,result,args in [
            ('open',ptr,[C.c_char_p,C.c_size_t,C.c_double,C.c_int]),
            ('mix',None,[ptr,C.c_float,C.c_float]),
            ('pause',None,[ptr]),('start',C.c_int,[ptr]),('active',C.c_int,[ptr]),('close',None,[ptr])]:
            fn=getattr(self.lib,'audio_'+name)
            fn.restype=result
            fn.argtypes=args

    def play(self,key,data,offset,loops,mix):
        self.stop(key)
        handle=self.lib.audio_open(data,len(data),offset,loops)
        if handle:
            self.players[key]=handle
            self.mix(key,mix)
            if self.lib.audio_start(handle):
                self.started+=1
                return
            self.stop(key)
        self.failed+=1
        if self.failed==1:print("Riproduzione audio non disponibile")

    def mix(self,key,mix):
        if key in self.players:
            self.lib.audio_mix(self.players[key],mix['volume'],mix['pan'])

    def stop(self,key):
        handle=self.players.pop(key,None)
        if handle:self.lib.audio_close(handle)

    def reap(self):
        for key,handle in list(self.players.items()):
            if not self.lib.audio_active(handle):self.stop(key)

    def pause(self):
        self.reap()
        for handle in self.players.values():self.lib.audio_pause(handle)

    def resume(self):
        for handle in self.players.values():self.lib.audio_start(handle)

    def close(self):
        for key in list(self.players):self.stop(key)
