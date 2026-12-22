"""Diagnostic startup of the supplied game's translated Root class."""
from host import Air,Stop

def boot(a):
    # Static AIR defaults read during the first initialization of Main.
    for cls in ("SD","Assets","Cutscene","Menu","MobileHandler","Main","OpCode","Register","Sampler","AGALMiniAssembler"):
        a.call(a.types[cls][0]["cctor"],a.globals[cls][1])
    root=a.new('Root')
    a.call(5,a.globals['Root'][1])
    a.call(6,root)
    return root

def resize(a):
    if not getattr(a,'starling_initialized',False):
        for name in ('Event','EventDispatcher','DisplayObject','VertexData','Quad','QuadBatch','BitmapFont','Button','Scene_Home','Scene_Armory','WorldClock','Bone','TextField','BlendMode','MatrixUtil','SubTexture','Texture','DisplayObjectContainer','Starling'):
            a.call(a.types[name][0]['cctor'],a.globals[name][1])
        a.starling_initialized=True
    event=a._display('flash.events.Event')
    a.fire('resize',event)
    a.fire('resize',event)

def main():
    a=Air()
    root=boot(a)
    print('Root inizializzato. Eventi:',sorted(name for stage,name in a.listeners if stage==a.stage))
    error=None
    try:
        resize(a)
        tick=a._display('flash.events.Event')
        for _ in range(3):a.fire('enterFrame',tick)
    except Stop as exc:
        error=exc
    print('Stage simulato, larghezza, altezza, FPS:',*[a.static('Root',key) for key in ('WIDTH','HEIGHT','FPS')])
    print('Bitmap in memoria:',a.bitmaps.get(a.get(root,'loadImg')))
    if error:
        print('Avvio parziale:',error)
        for failure in a.failures:print('Servizio mancante:',failure)
        return 2
    print('Resize e tre eventi enterFrame completati senza finestra.')
    for _,mode,profile in a.context_requests:
        print('Stage3D in attesa di un backend grafico.',mode,profile)
    print('Nessuna immagine renderizzata. Main non avviato.')
    return 0

if __name__=='__main__':raise SystemExit(main())
