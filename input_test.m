#import <AppKit/AppKit.h>
#import <QuartzCore/QuartzCore.h>
#import "input_view.h"
#include <assert.h>
int main(void){
 @autoreleasepool {
    GameView *v=[[GameView alloc]initWithFrame:NSMakeRect(0,0,896,672)];
    [v loadBindings:defaultsForInput()];
    [v key:@"Z" pressed:YES];
    [v key:@"X" pressed:YES];
    [v key:@"X" pressed:NO];
    assert(v.input.count==1);
    [v key:@"Z" pressed:NO];
    assert(v.input.count==2 && [v.input[1][0] intValue]==208);
    [v.input removeAllObjects];
    NSMutableDictionary *d=[defaultsForInput() mutableCopy];
    assignBinding(d,0,@"Right mouse");
    [v loadBindings:d];
    [v key:@"Z" pressed:YES];
    assert(!v.input.count);
    [v key:@"Right mouse" pressed:YES];
    [v cancelHold];
    assert(v.input.count==2);
    [v.input removeAllObjects];
    d[@"controller"]=@YES;
    [v loadBindings:d];
    [v key:@"Z" pressed:YES];
    assert(!v.input.count);
    [v padMask:1 dx:0 dy:0 elapsed:.03];
    [v padMask:1 dx:0 dy:0 elapsed:.03];
    [v padMask:0 dx:0 dy:0 elapsed:.03];
    assert(v.input.count==2 && [v.input[0][1] intValue]==190);
    [v.input removeAllObjects];
    [v padMask:1<<7 dx:0 dy:0 elapsed:.03];
    [v padMask:0 dx:0 dy:0 elapsed:.03];
    assert([v.input[0][1] intValue]==805);
    [v.input removeAllObjects];
    [v padMask:4 dx:1 dy:0 elapsed:.03];
    [v padMask:4 dx:1 dy:0 elapsed:.03];
    [v padMask:0 dx:0 dy:0 elapsed:.03];
    assert(v.input.count==3 && [v.input[0][1] doubleValue]>512 && [v.input[1][0] intValue]==209);
    [v.input removeAllObjects];
    [v padMask:256 dx:0 dy:0 elapsed:.03];
    [v padMask:256 dx:0 dy:0 elapsed:.03];
    assert(v.input.count==1 && [v.input[0][0] intValue]==210);
    [v.input removeAllObjects];
    GCController *pad=[GCController controllerWithExtendedGamepad];
    [pad.extendedGamepad.buttonA setValue:1];
    [v sampleDevice:pad elapsed:.03];
    assert([v.input[0][0] intValue]==207);
    [v sampleDevice:nil elapsed:.03];
    assert([v.input[1][0] intValue]==208);
    [v key:@"Right mouse" pressed:YES];
    assert(v.input.count==3);
    [pad.extendedGamepad.buttonA setValue:0];
    [v sampleDevice:pad elapsed:.03];
    assert(v.input.count==4 && !v.held);
    assignBinding(d,0,@"B / Circle");
    [v loadBindings:d];
    [pad.extendedGamepad.buttonB setValue:1];
    [v sampleDevice:pad elapsed:.03];
    assert(v.input.count==1 && [v.input[0][1] intValue]==190);
    [pad.extendedGamepad.buttonB setValue:0];
    [v sampleDevice:pad elapsed:.03];
    assert(v.input.count==2);
    puts("Native virtual pad, hotplug and fallback OK");
    puts("Jump / fire / pause / drag / mode switch OK");
 }
}
