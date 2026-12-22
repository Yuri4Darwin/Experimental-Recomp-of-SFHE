static NSButton *debugButton;
static NSTextField *debugSummary;
static NSInteger limitFPS(void){
    NSInteger n=[NSUserDefaults.standardUserDefaults integerForKey:@"fpsLimit"];
    return n==60||n==120?n:30;
}
static void refreshDebug(void){
    NSUserDefaults *d=NSUserDefaults.standardUserDefaults;
    debugSummary.stringValue=[NSString stringWithFormat:@"%ld FPS limit  ·  Logs %@",(long)limitFPS(),[d boolForKey:@"logs"]?@"on":@"off"];
}
@interface DebugPanel:NSObject
@property(strong) NSWindow *sheet;
@property(strong) NSSegmentedControl *limit;
@property(strong) NSSwitch *show,*logs;
-(void)present;
@end
static DebugPanel *debugPanel;
@implementation DebugPanel
-(void)text:(NSString *)str y:(int)y size:(int)size{
    NSTextField *l=[NSTextField wrappingLabelWithString:str];
    l.frame=NSMakeRect(26,y,395,46);
    l.font=[NSFont systemFontOfSize:size weight:size>13?NSFontWeightSemibold:NSFontWeightRegular];
    l.textColor=rgb(size>13?0xf0f5fc:0xb0bbcd);
    [self.sheet.contentView addSubview:l];
}
-(void)openLogs:(id)sender{
    NSString *dir=[@"~/Library/Logs/Experimental Recomp of SFHE" stringByExpandingTildeInPath];
    if([NSFileManager.defaultManager createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:nil])
        [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:dir]];
    else NSBeep();
}
-(void)finish:(NSButton *)sender{
    if(sender.tag){
        NSUserDefaults *d=NSUserDefaults.standardUserDefaults;
        [d setBool:self.show.state==NSControlStateValueOn forKey:@"fps"];
        [d setBool:self.logs.state==NSControlStateValueOn forKey:@"logs"];
        [d setInteger:30<<self.limit.selectedSegment forKey:@"fpsLimit"];
        [self.show setState:[d boolForKey:@"fps"]];
        [d synchronize];
        refreshDebug();
    }
    [window endSheet:self.sheet];
}
-(void)present{
    NSRect rect=NSMakeRect(0,0,448,388);
    self.sheet=[[NSWindow alloc]initWithContentRect:rect styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
    self.sheet.appearance=window.appearance;
    self.sheet.contentView=[[SettingsView alloc]initWithFrame:rect];
    [self text:@"Debug" y:18 size:24];
    [self text:@"Frame rate limit" y:68 size:15];
    self.limit=[NSSegmentedControl segmentedControlWithLabels:@[@"30 FPS",@"60 FPS",@"120 FPS"] trackingMode:NSSegmentSwitchTrackingSelectOne target:nil action:nil];
    self.limit.frame=NSMakeRect(22,96,404,32);
    self.limit.selectedSegment=limitFPS()==30?0:limitFPS()==60?1:2;
    [self.sheet.contentView addSubview:self.limit];
    [self text:@"Higher limits smooth movement with interpolation. Game logic stays at 30 updates per second." y:137 size:13];
    for(int i=0;i<2;i++){
        NSString *name=i?@"Generate logs":@"Show FPS";
        [self text:name y:193+i*49 size:16];
        NSSwitch *s=[[NSSwitch alloc]initWithFrame:NSMakeRect(379,189+i*49,42,26)];
        s.accessibilityLabel=name;
        s.state=[NSUserDefaults.standardUserDefaults boolForKey:i?@"logs":@"fps"];
        if(i)self.logs=s;else self.show=s;
        [self.sheet.contentView addSubview:s];
    }
    [self text:@"Save performance data and errors locally for each session." y:272 size:13];
    for(int i=0;i<3;i++){
        NSButton *b=[NSButton buttonWithTitle:@[@"Open logs",@"Cancel",@"Save"][i] target:self action:i?@selector(finish:):@selector(openLogs:)];
        b.frame=NSMakeRect(i?219+(i-1)*105:19,328,i?100:125,34);
        b.tag=i==2;if(i)b.keyEquivalent=i==2?@"\r":@"\033";
        [self.sheet.contentView addSubview:b];
    }
    [window beginSheet:self.sheet completionHandler:nil];
}
@end
