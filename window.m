#import <AppKit/AppKit.h>
#import <QuartzCore/QuartzCore.h>

#include "overlay.h"
#include "input_view.h"
static NSWindow *window;
static GameView *view;
int game_open(void){
 @autoreleasepool {
    if(!NSThread.isMainThread)return 0;
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
    [NSApp finishLaunching];
    NSRect rect=NSMakeRect(0,0,896,672);
    window=[[NSWindow alloc] initWithContentRect:rect styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskResizable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
    window.releasedWhenClosed=NO;
    window.title=@"Experimental Recomp of SFHE · Metal";
    window.contentAspectRatio=NSMakeSize(4,3);
    window.backgroundColor=NSColor.blackColor;
    view=[[GameView alloc] initWithFrame:rect];

    view.wantsLayer=YES;
    view.layer.contentsGravity=kCAGravityResizeAspect;
    window.contentView=view;
    setupOverlay(view.layer);
    [view loadBindings:decodeInput(NSProcessInfo.processInfo.environment[@"EXTRACTION_INPUT"])];
    [view refreshTitle];
    [window makeFirstResponder:view];
    [window center];[window makeKeyAndOrderFront:nil];
    return window.isVisible;
 }
}
int game_poll(double *xy){
 @autoreleasepool {
    NSEvent *event;
    while((event=[NSApp nextEventMatchingMask:NSEventMaskAny untilDate:nil inMode:NSDefaultRunLoopMode dequeue:YES])){
        [NSApp sendEvent:event];
    }
    [NSApp updateWindows];
    [view pollPad];
    if(!window.isVisible && !window.isMiniaturized)return -1;
    NSArray<NSNumber *> *entry=view.input.firstObject;
    if(!entry)return 0;
    xy[0]=entry[1].doubleValue;xy[1]=entry[2].doubleValue;
    [view.input removeObjectAtIndex:0];return entry[0].intValue;
 }
}
void *game_display(void *device){
 @autoreleasepool {
    if(!device || !view)return NULL;
    CAMetalLayer *screen=[CAMetalLayer layer];
    screen.device=(__bridge id<MTLDevice>)device;
    screen.framebufferOnly=NO;
    screen.frame=view.layer.bounds;
    screen.autoresizingMask=kCALayerWidthSizable|kCALayerHeightSizable;
    screen.drawableSize=CGSizeMake(1024,768);
    screen.contentsGravity=kCAGravityResizeAspect;
    [view.layer insertSublayer:screen atIndex:0];
    return (__bridge void *)screen;
 }
}
void game_presented(void){
 @autoreleasepool {countFrame();}
}
int game_frame(const void *rgba){
 @autoreleasepool {
    NSData *data=[NSData dataWithBytes:rgba length:1024*768*4];
    CGDataProviderRef provider=CGDataProviderCreateWithCFData((__bridge CFDataRef)data);
    CGColorSpaceRef space=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGImageRef image=CGImageCreate(1024,768,8,32,4096,space,(CGBitmapInfo)kCGImageAlphaPremultipliedLast,provider,NULL,true,kCGRenderingIntentDefault);
    CGColorSpaceRelease(space);CGDataProviderRelease(provider);
    if(!image)return 0;
    [CATransaction begin];[CATransaction setDisableActions:YES];
    countFrame();
    view.layer.contents=(__bridge id)image;
    [CATransaction commit];[CATransaction flush];CGImageRelease(image);return 1;
 }
}
void game_close(void){
 @autoreleasepool {[window close];window=nil;view=nil;}
}

void game_paused(int paused){
 @autoreleasepool {since=0;frames=0;view.paused=paused!=0;[view refreshTitle];}
}

#include "offline.h"
