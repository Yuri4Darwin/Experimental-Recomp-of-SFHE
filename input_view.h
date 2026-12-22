#import "controls.h"
#import <GameController/GameController.h>

@interface GameView:NSView
@property(strong) NSMutableArray<NSArray<NSNumber *> *> *input;
@property(strong) NSDictionary *bindings;
@property(copy) NSString *held;
@property NSPoint last,cursorPoint;
@property(strong) CALayer *marker;
@property(strong) GCController *device;
@property NSUInteger previous;
@property double lastPoll;
@property BOOL paused,keyboardFallback;
@end

@implementation GameView
-(BOOL)isFlipped{return YES;}
-(BOOL)acceptsFirstResponder{return YES;}
-(BOOL)usingPad{return [self.bindings[@"controller"] boolValue];}
-(void)loadBindings:(NSDictionary *)bindings{
    self.input=[NSMutableArray array];
    self.bindings=bindings;self.keyboardFallback=NO;
    self.cursorPoint=NSMakePoint(512,384);
    self.previous=0;
    self.held=nil;
    [self.marker removeFromSuperlayer];
    if(self.usingPad){
        self.marker=[CALayer layer];
        self.marker.bounds=CGRectMake(0,0,18,18);
        self.marker.cornerRadius=9;
        self.marker.borderColor=NSColor.whiteColor.CGColor;
        self.marker.borderWidth=2;
        self.marker.backgroundColor=[NSColor colorWithRed:1 green:.5 blue:.1 alpha:.9].CGColor;
        self.marker.shadowOpacity=1;self.marker.shadowRadius=3;
        self.marker.hidden=YES;
        [self.layer addSublayer:self.marker];
    }
}
-(void)event:(int)kind at:(NSPoint)p{
    if(kind==209 && self.input.lastObject.firstObject.intValue==209)[self.input removeLastObject];
    [self.input addObject:@[@(kind),@(p.x),@(p.y)]];
    self.last=p;
}
-(void)cancelHold{
    if(self.held)[self event:208 at:self.last];
    self.held=nil;
}
-(void)action:(NSUInteger)n source:(NSString *)source down:(BOOL)down point:(NSPoint)point{
    if(n==NSNotFound)return;
    if(!down){
        if([self.held isEqual:source]){
            if(n==4)self.last=point;
            [self cancelHold];
        }
        return;
    }
    if(n==2){
        [self cancelHold];
        [self event:210 at:NSZeroPoint];
        return;
    }
    if(self.held||self.paused)return;
    if(n==0)point=NSMakePoint(190,620);
    if(n==1)point=NSMakePoint(805,650);
    if(n==3)point=NSMakePoint(512,384);
    self.held=source;
    [self event:207 at:point];
    if(n==3)[self cancelHold];
}
-(void)key:(NSString *)name pressed:(BOOL)down{
    if(!name || (self.usingPad && !self.keyboardFallback))return;
    NSArray *bindings=self.bindings[@"keyboard"];
    NSUInteger index=[bindings indexOfObject:name];
    if(index==NSNotFound && [name isEqual:@"Return"] && [bindings[3] isEqual:@"Space"])index=3;
    [self action:index source:name down:down point:NSZeroPoint];
}
-(void)keyDown:(NSEvent *)e{
    if(e.keyCode==53){[self.window close];return;}
    if(e.modifierFlags & NSEventModifierFlagCommand){[super keyDown:e];return;}
    if(!e.isARepeat)[self key:keyName(e.keyCode,e.charactersIgnoringModifiers) pressed:YES];
}
-(void)keyUp:(NSEvent *)e{[self key:keyName(e.keyCode,e.charactersIgnoringModifiers) pressed:NO];}
-(void)rightMouseDown:(NSEvent *)e{[self key:@"Right mouse" pressed:YES];}
-(void)rightMouseUp:(NSEvent *)e{[self key:@"Right mouse" pressed:NO];}
-(void)otherMouseDown:(NSEvent *)e{if(e.buttonNumber==2)[self key:@"Middle mouse" pressed:YES];}
-(void)otherMouseUp:(NSEvent *)e{if(e.buttonNumber==2)[self key:@"Middle mouse" pressed:NO];}
-(void)pointer:(NSEvent *)e kind:(int)kind{
    NSPoint p=[self convertPoint:e.locationInWindow fromView:nil];
    NSSize size=self.bounds.size;
    CGFloat scale=MIN(size.width/1024,size.height/768);
    if(scale<=0)return;
    p=NSMakePoint((p.x-size.width/2)/scale+512,(p.y-size.height/2)/scale+384);
    if(kind==207 && !NSPointInRect(p,NSMakeRect(0,0,1024,768)))return;
    if(kind==209){
        if([self.held isEqual:@"mouse"])[self event:209 at:p];
    }else [self action:4 source:@"mouse" down:kind==207 point:p];
}
-(void)mouseDown:(NSEvent *)e{[self pointer:e kind:207];}
-(void)mouseUp:(NSEvent *)e{[self pointer:e kind:208];}
-(void)mouseDragged:(NSEvent *)e{[self pointer:e kind:209];}
-(void)padMask:(NSUInteger)mask dx:(double)x dy:(double)y elapsed:(double)dt{
    NSPoint p=self.cursorPoint;
    if(fabs(x)<.16)x=0;
    if(fabs(y)<.16)y=0;
    double speed=MIN(.065,dt)*630;
    p.x=fmax(1,fmin(1023,p.x+x*fabs(x)*speed));
    p.y=fmax(1,fmin(767,p.y-y*fabs(y)*speed));
    BOOL moved=!NSEqualPoints(p,self.cursorPoint);
    self.cursorPoint=p;
    NSSize s=self.bounds.size;
    CGFloat scale=MIN(s.width/1024,s.height/768);
    [CATransaction begin];[CATransaction setDisableActions:YES];
    self.marker.position=CGPointMake(s.width/2+(p.x-512)*scale,s.height/2+(p.y-384)*scale);
    [CATransaction commit];
    NSArray *names=padNames(),*actions=self.bindings[@"gamepad"];
    NSUInteger changed=mask^self.previous;
    self.previous=mask;
    // Release before handling a new press in the same frame.
    for(int pressed=0;pressed<=1;pressed++){
        for(NSUInteger i=0;i<names.count;i++){
            NSUInteger bit=1u<<i;
            if((changed&bit) && !!(mask&bit)==pressed)
                [self action:[actions indexOfObject:names[i]] source:names[i] down:pressed point:p];
        }
    }
    if(moved && [self.held isEqual:actions[4]] && !NSEqualPoints(p,self.last))[self event:209 at:p];
}
-(void)refreshTitle{
    NSString *pause=self.bindings[(self.usingPad && self.device)?@"gamepad":@"keyboard"][2];
    NSString *mode=self.usingPad?(self.device?@"Controller":@"Controller disconnected · Keyboard active"):@"Mouse & Keyboard";
    self.window.title=self.paused?[NSString stringWithFormat:@"Experimental Recomp of SFHE · Paused · Press %@ to resume",pause]:[NSString stringWithFormat:@"Experimental Recomp of SFHE · %@",mode];
}
-(void)pollPad{
    if(!self.window.isKeyWindow){
        [self cancelHold];self.previous=0;return;
    }
    if(!self.usingPad)return;
    double now=CACurrentMediaTime();
    double elapsed=now-self.lastPoll;
    if(elapsed<.004)return;
    self.lastPoll=now;
    GCController *device=nil;
    for(GCController *c in GCController.controllers)if(c.extendedGamepad){device=c;break;}
    [self sampleDevice:device elapsed:elapsed];
}
-(void)sampleDevice:(GCController *)device elapsed:(double)elapsed{
    if(device!=self.device || self.keyboardFallback!=(device==nil)){
        [self cancelHold];self.previous=0;
        self.device=device;self.keyboardFallback=!device;
        self.marker.hidden=!device;
        [self refreshTitle];
    }
    GCExtendedGamepad *g=device.extendedGamepad;
    if(!g)return;
    NSUInteger mask=g.buttonA.pressed | (g.buttonB.pressed<<1) | (g.buttonX.pressed<<2) |
        (g.buttonY.pressed<<3) | (g.leftShoulder.pressed<<4) | (g.rightShoulder.pressed<<5) |
        (g.leftTrigger.pressed<<6) | (g.rightTrigger.pressed<<7) | (g.buttonMenu.pressed<<8);
    double x=g.dpad.xAxis.value,y=g.dpad.yAxis.value;
    [self padMask:mask dx:x?x:g.leftThumbstick.xAxis.value dy:y?y:g.leftThumbstick.yAxis.value elapsed:elapsed];
}
@end
