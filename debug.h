static NSButton *debugButton;
// Session only. Restarting the launcher always restores normal saving.
static int cheatMask;
static int startingGold = -1;
static NSTextField *debugSummary;
static NSInteger limitFPS(void){
    NSInteger n=[NSUserDefaults.standardUserDefaults integerForKey:@"fpsLimit"];
    return n==60||n==120?n:30;
}
static void refreshDebug(void){
    NSUserDefaults *d=NSUserDefaults.standardUserDefaults;
    debugSummary.stringValue=[NSString stringWithFormat:@"%ld FPS  ·  Logs %@%@",(long)limitFPS(),[d boolForKey:@"logs"]?@"on":@"off",(cheatMask || startingGold>=0)?@"  ·  Cheats":@""];
}
@interface DebugPanel:NSObject
@property(strong) NSWindow *sheet;
@property(strong) NSTextField *gold;
@property(strong) NSSegmentedControl *limit;
@property(strong) NSSwitch *show,*logs,*health,*ammo,*missions;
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
        NSString *amount=self.gold.stringValue;
        NSCharacterSet *invalid=[NSCharacterSet characterSetWithCharactersInString:@"0123456789"].invertedSet;
        if(amount.length>8 || [amount rangeOfCharacterFromSet:invalid].location!=NSNotFound){
            NSBeep();
            [self.gold selectText:nil];
            return;
        }
        startingGold=amount.length?amount.intValue:-1;
        NSUserDefaults *d=NSUserDefaults.standardUserDefaults;
        [d setBool:self.show.state==NSControlStateValueOn forKey:@"fps"];
        [d setBool:self.logs.state==NSControlStateValueOn forKey:@"logs"];
        [d setInteger:30<<self.limit.selectedSegment forKey:@"fpsLimit"];
        [self.show setState:[d boolForKey:@"fps"]];
        cheatMask=(self.health.state?1:0)|(self.ammo.state?2:0)|(self.missions.state?4:0);
        [d synchronize];
        refreshDebug();
    }
    [window endSheet:self.sheet];
}
-(void)present{
    NSRect rect=NSMakeRect(0,0,448,548);
    self.sheet=[[NSWindow alloc]initWithContentRect:rect styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
    self.sheet.appearance=window.appearance;
    self.sheet.contentView=[[SettingsView alloc]initWithFrame:rect];
    [self text:@"Debug" y:18 size:24];
    [self text:@"Frame rate limit" y:56 size:15];
    self.limit=[NSSegmentedControl segmentedControlWithLabels:@[@"30 FPS",@"60 FPS",@"120 FPS"] trackingMode:NSSegmentSwitchTrackingSelectOne target:nil action:nil];
    self.limit.frame=NSMakeRect(22,80,404,32);
    self.limit.selectedSegment=limitFPS()==30?0:limitFPS()==60?1:2;
    [self.sheet.contentView addSubview:self.limit];
    [self text:@"Higher limits smooth movement with interpolation. Game logic stays at 30 updates per second." y:117 size:13];
    [self text:@"Cheats" y:246 size:18];
    [self text:@"Starting gold" y:399 size:15];
    self.gold=[[NSTextField alloc] initWithFrame:NSMakeRect(194,393,226,28)];
    self.gold.placeholderString=@"Blank = off · 0–99999999";
    self.gold.accessibilityLabel=@"Starting gold";
    self.gold.toolTip=@"Enter up to eight digits. Leave blank to use your normal balance.";
    if(startingGold>=0)self.gold.stringValue=[@(startingGold) stringValue];
    [self.sheet.contentView addSubview:self.gold];
    [self text:@"Cheats disable saving for this game session. Restart the launcher to reset them." y:436 size:13];
    NSArray *titles=@[@"Show FPS",@"Generate logs",@"Extra health + auto refill",@"Unlimited ammo",@"Unlock all missions"];
    NSUserDefaults *defaults=NSUserDefaults.standardUserDefaults;
    for(int i=0;i<5;i++){
        int y=i<2?168+i*37:282+(i-2)*37;
        [self text:titles[i] y:y size:15];
        NSSwitch *s=[[NSSwitch alloc]initWithFrame:NSMakeRect(379,y-4,42,26)];
        s.accessibilityLabel=titles[i];
        s.state=i<2?[defaults boolForKey:i?@"logs":@"fps"]:!!(cheatMask & (1<<(i-2)));
        switch(i){
            case 0:self.show=s;break;
            case 1:self.logs=s;break;
            case 2:self.health=s;break;
            case 3:self.ammo=s;break;
            case 4:self.missions=s;break;
        }
        [self.sheet.contentView addSubview:s];
    }
    for(int i=0;i<3;i++){
        NSButton *b=[NSButton buttonWithTitle:@[@"Open logs",@"Cancel",@"Save"][i] target:self action:i?@selector(finish:):@selector(openLogs:)];
        b.frame=NSMakeRect(i?219+(i-1)*105:19,490,i?100:125,34);
        b.tag=i==2;if(i)b.keyEquivalent=i==2?@"\r":@"\033";
        [self.sheet.contentView addSubview:b];
    }
    [window beginSheet:self.sheet completionHandler:nil];
}
@end
