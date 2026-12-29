#import <AppKit/AppKit.h>
#import <QuartzCore/QuartzCore.h>
extern void start_job(const char *,int,const char *,int);
static NSColor *rgb(int c){
    return [NSColor colorWithSRGBRed:((c>>16)&255)/255. green:((c>>8)&255)/255. blue:(c&255)/255. alpha:1];
}
static NSImage *asset(NSString *file){
    return [[NSImage alloc] initWithContentsOfFile:[NSBundle.mainBundle.resourcePath stringByAppendingPathComponent:file]];
}
@interface Panel:NSView

@end
@implementation Panel
-(BOOL)isFlipped{return YES;}
-(void)drawRect:(NSRect)rect{
    [rgb(0x10151e) setFill]; NSRectFill(self.bounds);
    NSGradient *bg=[[NSGradient alloc] initWithStartingColor:rgb(0x203757) endingColor:rgb(0x101827)];
    [bg drawInRect:NSMakeRect(0,0,328,488) angle:90];
    [rgb(0xff9c36) setFill]; NSRectFill(NSMakeRect(36,168,46,5));
    [@"SFHE" drawAtPoint:NSMakePoint(32,177) withAttributes:@{NSFontAttributeName:[NSFont systemFontOfSize:82 weight:NSFontWeightBlack],NSForegroundColorAttributeName:NSColor.whiteColor}];
    [@"BETA 1.0.0" drawAtPoint:NSMakePoint(36,282) withAttributes:@{NSFontAttributeName:[NSFont monospacedSystemFontOfSize:18 weight:NSFontWeightBold],NSForegroundColorAttributeName:rgb(0xffad59)}];
    [@"Commando" drawAtPoint:NSMakePoint(35,309) withAttributes:@{NSFontAttributeName:[NSFont systemFontOfSize:27 weight:NSFontWeightSemibold],NSForegroundColorAttributeName:rgb(0xd9e6f4)}];
    [@"Yuri4Darwin" drawAtPoint:NSMakePoint(36,436) withAttributes:@{NSFontAttributeName:[NSFont systemFontOfSize:16 weight:NSFontWeightSemibold],NSForegroundColorAttributeName:rgb(0xb7c9e6)}];
    [rgb(0x2a3241) setFill];
    for(int y=139;y<=291;y+=76)NSRectFill(NSMakeRect(364,y,352,1));
}
@end
@interface Primary:NSButton
@end
@implementation Primary
-(void)drawRect:(NSRect)r{
    [(self.enabled?rgb(self.highlighted?0xffbe6a:0xff9c36):rgb(0x323d50)) setFill];
    [[NSBezierPath bezierPathWithRoundedRect:self.bounds xRadius:10 yRadius:10]fill];
    NSDictionary *attrs=@{NSFontAttributeName:[NSFont systemFontOfSize:18 weight:NSFontWeightBold],NSForegroundColorAttributeName:self.enabled?rgb(0x15191f):rgb(0xe4e9f2)};
    NSSize size=[self.title sizeWithAttributes:attrs];
    [self.title drawAtPoint:NSMakePoint((self.bounds.size.width-size.width)/2,(self.bounds.size.height-size.height)/2) withAttributes:attrs];
}
@end
static NSWindow *window;
static Panel *panel;
static NSSwitch *credit;
static Primary *button;
static NSTextField *statusLabel,*note;
static BOOL playable,busy;
#import "settings.h"
#import "debug.h"
static NSTextField *label(NSString *text,int x,int y,int size,int color,CGFloat weight){
    NSTextField *l=[NSTextField labelWithString:text];
    l.font=[NSFont systemFontOfSize:size weight:weight];
    l.textColor=rgb(color);
    l.frame=NSMakeRect(x,y,716-x,size+9);
    [panel addSubview:l];return l;
}
@interface Controller:NSObject<NSWindowDelegate,NSApplicationDelegate>
@end
static Controller *controller;
static NSSwitch *toggle(int y,NSString *name,NSString *key){
    NSSwitch *s=[[NSSwitch alloc]initWithFrame:NSMakeRect(674,y,42,26)];
    s.accessibilityLabel=name;
    s.identifier=key;
    s.state=[NSUserDefaults.standardUserDefaults boolForKey:key];
    s.target=controller;s.action=@selector(changed:);
    [panel addSubview:s];return s;
}
static void displayState(NSString *msg,NSString *title,int state){
    busy=state>=2;
    if(!busy)playable=state==1;
    button.title=busy?(state==2?@"Recompiling…":@"Playing"):title;
    editControls.enabled=button.enabled=credit.enabled=debugButton.enabled=!busy;
    button.needsDisplay=YES;
    statusLabel.stringValue=busy?(state==2?@"●   BUILD IN PROGRESS":@"●   IN GAME"):(playable?@"●   READY TO PLAY":@"●   SETUP REQUIRED");
    statusLabel.textColor=rgb(playable?0x65e5b3:0xffb258);
    note.stringValue=msg.length?msg:(playable?@"Esc to quit and return to the launcher":@"Choose your original Extraction HD IPA to build the game on this Mac.");
    note.textColor=rgb(!busy && msg.length?0xff9a87:0xb0bbcd);
}
@implementation Controller
-(BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)app{return YES;}
-(BOOL)windowShouldClose:(NSWindow *)sender{return !busy;}
-(NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)sender{return busy?NSTerminateCancel:NSTerminateNow;}
-(void)changed:(NSSwitch *)sender{
    [NSUserDefaults.standardUserDefaults setBool:sender.state==NSControlStateValueOn forKey:sender.identifier];
}
-(void)debug:(id)sender{
    if(busy||window.attachedSheet)return;
    debugPanel=[DebugPanel new];[debugPanel present];
}
-(void)configure:(id)sender{
    if(busy || window.attachedSheet)return;
    editor=[InputEditor new];[editor present];
}
-(void)invoke:(id)sender{
    if(busy)return;
    NSURL *url=nil;
    if(!playable){
        NSOpenPanel *picker=NSOpenPanel.openPanel;
        picker.title=@"Select the original Extraction HD IPA";
        picker.prompt=@"Recompile";
        picker.allowsMultipleSelection=NO;
        picker.canChooseDirectories=NO;
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
        picker.allowedFileTypes=@[@"ipa"];
#pragma clang diagnostic pop
        if([picker runModal]!=NSModalResponseOK)return;
        url=picker.URL;
    }
    displayState(playable?@"Starting Experimental Recomp of SFHE…":@"Preparing files…",@"",playable?3:2);
    start_job(url.fileSystemRepresentation,(credit.state?1:0)|([NSUserDefaults.standardUserDefaults boolForKey:@"fps"]?2:0)|([NSUserDefaults.standardUserDefaults boolForKey:@"logs"]?4:0)|(cheatMask<<3)|((int)limitFPS()<<8),encodeInput(currentProfile()).UTF8String,startingGold);
}
@end
void update_ui(const char *msg,const char *title,int state){
    NSString *m=@(msg),*t=@(title);
    dispatch_async(dispatch_get_main_queue(),^{
        displayState(m,t,state);
        if(state==3)[window orderOut:nil];
        if(state<2){[window makeKeyAndOrderFront:nil];[NSApp activateIgnoringOtherApps:YES];}
    });
}
void show_ui(const char *title,int ready){
 @autoreleasepool {
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
    controller=[Controller new];NSApp.delegate=controller;
    [NSUserDefaults.standardUserDefaults registerDefaults:@{@"credit":@YES,@"fps":@YES}];
    [NSApp finishLaunching];
    NSRect rect=NSMakeRect(0,0,752,488);
    window=[[NSWindow alloc]initWithContentRect:rect styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
    window.delegate=controller;
    window.releasedWhenClosed=NO;
    window.title=@"Experimental Recomp of SFHE";
    window.appearance=[NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    panel=[[Panel alloc]initWithFrame:rect];window.contentView=panel;
    statusLabel=label(@"",364,35,12,0x65e5b3,NSFontWeightBold);
    label(@"Experimental Recomp of SFHE",362,66,23,0xffffff,NSFontWeightHeavy);
    label(@"Apple Silicon   /   Metal   /   ARM64",364,106,13,0x9caec6,NSFontWeightMedium);
    label(@"Watermark",364,156,16,0xffffff,NSFontWeightSemibold);
    NSImageView *photo=[NSImageView imageViewWithImage:asset(@"avatar.jpg")];
    photo.frame=NSMakeRect(364,181,20,20);photo.wantsLayer=YES;photo.layer.cornerRadius=10;photo.layer.masksToBounds=YES;[panel addSubview:photo];
    label(@"recomp by Yuri4Darwin",391,182,13,0xb0bbcd,NSFontWeightRegular);
    credit=toggle(164,@"Watermark",@"credit");
    label(@"Debug",364,232,16,0xffffff,NSFontWeightSemibold);
    debugSummary=label(@"",364,257,13,0xb0bbcd,NSFontWeightRegular);
    refreshDebug();
    debugButton=[NSButton buttonWithTitle:@"Debug…" target:controller action:@selector(debug:)];
    debugButton.frame=NSMakeRect(600,237,120,34);
    [panel addSubview:debugButton];
    currentMode=label(modeTitle(currentProfile()),364,309,15,0xeff4fc,NSFontWeightSemibold);
    editControls=[NSButton buttonWithTitle:@"Controls…" target:controller action:@selector(configure:)];
    editControls.frame=NSMakeRect(600,302,120,34);
    [panel addSubview:editControls];
    button=[[Primary alloc]initWithFrame:NSMakeRect(364,354,352,54)];
    button.target=controller;button.action=@selector(invoke:);button.bordered=NO;button.keyEquivalent=@"\r";
    [panel addSubview:button];
    note=[NSTextField wrappingLabelWithString:@""];
    note.font=[NSFont systemFontOfSize:13 weight:NSFontWeightMedium];
    note.frame=NSMakeRect(364,426,352,54);note.alignment=NSTextAlignmentCenter;[panel addSubview:note];
    displayState(@"",@(title),ready);
    [window center];[window makeKeyAndOrderFront:nil];[NSApp activateIgnoringOtherApps:YES];
    [NSApp run];
 }
}
