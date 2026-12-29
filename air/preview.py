"""Anteprima locale di Extraction HD. Non effettua accessi a servizi iOS."""
import argparse,ctypes as C,time,sys,os
from timing import fps_cap,samples,frame_delay
import cheats

def log(message):
    if os.getenv("SFHE_LOG")=="1":
        print(time.strftime("%H:%M:%S"),message,file=sys.stderr,flush=True)

from pathlib import Path
from metal import Air,Metal,Stop,boot,resize,lib
from capture import png
from pointer_air import Pointer

class DesktopInput:
    def __init__(self,pointer,audio):
        self.pointer=pointer
        self.audio=audio
        self.paused=False
        self.held=None

    def send(self,kind,x,y):
        if kind==210:
            if self.held:
                self.pointer.send(208,*self.held)
                self.held=None
            self.paused=not self.paused
            if self.audio:
                if self.paused:self.audio.pause()
                else:self.audio.resume()
        elif not self.paused:
            if kind==207 and self.held:return
            if kind!=207 and not self.held:return
            self.held=None if kind==208 else (x,y)
            self.pointer.send(kind,x,y)

def pump(a):
    if a.pending_io:return a.pump_io()
    if a.timeouts:return a.pump_timeout()
    return False

def progress_path(home):
    directory=home/'Library'/'Application Support'/'Extraction HD'
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    return directory/'progress.json'

def run(frames=0,automatic=False,window=True,capture=None,on_frame=None,*,save=True,sound=True):
    rate=fps_cap(os.getenv("SFHE_LIMIT"))
    log(f"Starting Metal, cap={rate}, logic=30 Hz")
    a=Air()
    cheats.configure(a,os.getenv("SFHE_CHEATS"),os.getenv("SFHE_GOLD"))
    if a.debug_cheats or a.debug_gold is not None:log(f"Debug cheats={a.debug_cheats}, progress saving disabled")
    if window and save:a.save_path=progress_path(Path.home())
    root=boot(a)
    if a.debug_gold is not None:a.static("SD","gold",a.debug_gold)
    resize(a)
    a.static("Root","DEBUG",0)
    a.call(387,a.globals["SH"][1])
    g=Metal()
    app=None
    try:
        if window and sound:
            from audio_air import Audio
            a.audio=Audio()
        device=lib.air_display_device(g.ptr) if window and not capture and not os.getenv("SFHE_READBACK") else None
        screen=None
        g.connect(a)
        now=time.monotonic_ns()
        a.clock_ns=lambda:now
        for _ in range(512):
            if not a.pending_io and not a.timeouts:break
            if not a.pending_io:now=max(now,a.timeouts[0][0])
            pump(a)
        if a.pending_io or a.timeouts:raise Stop("Caricamento incompleto")
        if a.pending_swf:
            from swf_air import load_soldier
            load_soldier(a)
        if window:
            app=C.CDLL(str(Path(__file__).with_name("air_window.dylib")))
            app.game_poll.argtypes=[C.POINTER(C.c_double)]
            app.game_frame.argtypes=[C.c_char_p]
            app.game_close.restype=None
            if not app.game_open():raise Stop("Finestra non disponibile")
            if device:
                app.game_display.argtypes=[C.c_void_p]
                app.game_display.restype=C.c_void_p
                app.game_presented.restype=None
                screen=app.game_display(device)
                if not screen:raise Stop("Cannot create the Metal display layer")
                log("Metal display enabled")
        main=a.get(root,'main')
        pointer=Pointer(a,main)
        if app:
            app.game_offline.argtypes=[C.c_int]
            app.game_offline.restype=None
            pointer.offline=lambda name:app.game_offline({'games':0,'news':1,'gift':2,'facebook':3,'twitter':3,'gamecenter':3,'soon':4,'shop':5}[name])
        controls=DesktopInput(pointer,a.audio)
        tick=a._display("flash.events.Event")
        point=(C.c_double*2)()
        start=now
        i=presented=0
        last_present=0
        checkpoint=time.monotonic()
        last_count=0
        logic=render=present=0.
        log(f"Ready, files={len(a.read_urls)}")

        while not frames or i<frames:
            before=time.monotonic()
            now=start+(i+1)*1_000_000_000//30
            if app:
                while True:
                    kind=app.game_poll(point)
                    if kind<0:return
                    if not kind:break
                    controls.send(kind,*point)
                    if kind==210:
                        app.game_paused(int(controls.paused))
                        last_present=0
                        log(f"paused={controls.paused}")
                if controls.paused:
                    time.sleep(1/30)
                    continue
            if on_frame:on_frame(i,pointer)
            if automatic and i and i%45==0 and i<=360:
                for kind in (207,208):pointer.send(kind,512.,384.)
            for _ in range(8):
                if not pump(a):break
            if a.debug_cheats:cheats.apply(a,a.debug_cheats)
            a.fire('enterFrame',tick)
            if a.audio:a.audio.reap()
            if app:
                logic+=time.monotonic()-before
                for fraction in samples(rate,time.monotonic()-before):
                    if fraction<1 and time.monotonic()-before>=fraction/30:continue
                    t=time.monotonic()
                    g.render(fraction)
                    rgba=None if screen else g.readback()
                    render+=time.monotonic()-t
                    delay=frame_delay(rate,last_present,time.monotonic())
                    if delay>0:time.sleep(delay)
                    last_present=time.monotonic()
                    if screen:
                        status=lib.air_present(g.ptr,screen)
                        if status==2:continue
                        if not status:raise Stop("Metal presentation failed")
                        app.game_presented()
                    elif not app.game_frame(rgba):raise Stop("Presentation failed")
                    present+=time.monotonic()-last_present
                    presented+=1
                if i%90==89:
                    elapsed=time.monotonic()-checkpoint
                    frames_in_sample=max(1,presented-last_count)
                    log(f"logic_ms={logic*1000/90:.2f} metal_ms={render*1000/frames_in_sample:.2f} present_ms={present*1000/frames_in_sample:.2f}")
                    logic=render=present=0.
                    log(f"tick={i+1} fps={(presented-last_count)/elapsed:.1f} draws={g.draws} heap={a.cursor} files={len(a.read_urls)} map={a.static('Stats_Maps','num')}")
                    checkpoint=time.monotonic()
                    last_count=presented
            else:
                g.render()
            i+=1
            if app:time.sleep(max(0.,1/30-(time.monotonic()-before)))
        if capture:capture.write_bytes(png(1024,768,g.pixels()))
        print('Fotogrammi',i,'draw',g.draws,'file',len(a.read_urls))
    except Exception as error:
        log(f"Failure tick={locals().get('i',0)} heap={a.cursor} last={getattr(a,'last',None)} error={error}")
        raise
    finally:
        log(f"Stopped ticks={locals().get('i',0)} presented={locals().get('presented',0)} draws={getattr(g,'draws',0)} heap={a.cursor}")
        if a.audio:a.audio.close()
        if app:app.game_close()
        g.close()

if __name__=='__main__':
    if os.getenv("SFHE_LOG")=="1":
        import faulthandler
        faulthandler.enable()
    parser=argparse.ArgumentParser()
    parser.add_argument('--frames',type=int,default=0)
    parser.add_argument('--automatic',action='store_true')
    parser.add_argument('--headless',action='store_true')
    parser.add_argument('--capture',type=Path)
    parser.add_argument('--no-save',action='store_true')
    parser.add_argument('--mute',action='store_true')
    opt=parser.parse_args()
    if opt.frames<0 or (opt.headless and not opt.frames):parser.error('Indicare --frames positivo')
    if opt.capture:opt.capture=opt.capture.absolute()
    try:run(opt.frames,opt.automatic,not opt.headless,opt.capture,save=not opt.no_save,sound=not opt.mute)
    except Stop as e:
        print("Anteprima interrotta",e)
        raise SystemExit(2)
