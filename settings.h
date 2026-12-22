#import "controls.h"

static NSDictionary *currentProfile(void){
    NSDictionary *d=[NSUserDefaults.standardUserDefaults dictionaryForKey:@"inputProfile"];
    return validInput(d)?d:defaultsForInput();
}
static NSString *modeTitle(NSDictionary *d){
    return [d[@"controller"] boolValue]?@"Controller":@"Mouse & Keyboard";
}
static NSButton *editControls;
static NSTextField *currentMode;
@interface SettingsView:NSView
@end
@implementation SettingsView
-(BOOL)isFlipped{return YES;}
-(void)drawRect:(NSRect)rect{[rgb(0x151d29) setFill];NSRectFill(self.bounds);}
@end
@interface InputEditor:NSObject
@property(strong) NSWindow *sheet;
@property(strong) NSMutableDictionary *draft;
@property(strong) NSSegmentedControl *mode;
@property(strong) NSArray<NSPopUpButton *> *menus;
@property(strong) NSTextField *hint;
@property(strong) NSTextField *selectLabel;
-(void)present;
@end
static InputEditor *editor;
@implementation InputEditor
-(NSTextField *)text:(NSString *)str frame:(NSRect)f size:(CGFloat)size{
    NSTextField *l=[NSTextField wrappingLabelWithString:str];
    l.frame=f;l.textColor=rgb(0xeff4fc);
    l.font=[NSFont systemFontOfSize:size weight:NSFontWeightSemibold];
    [self.sheet.contentView addSubview:l];return l;
}
-(void)refresh{
    BOOL pad=[self.draft[@"controller"] boolValue];
    self.mode.selectedSegment=pad?1:0;
    self.selectLabel.hidden=!pad;
    NSArray *bindings=self.draft[profileKey(self.draft)];
    for(NSPopUpButton *menu in self.menus){
        menu.hidden=menu.tag>=bindings.count;
        if(menu.hidden)continue;
        [menu removeAllItems];
        [menu addItemsWithTitles:pad?padNames():keys()];
        [menu selectItemWithTitle:bindings[menu.tag]];
    }
    self.hint.stringValue=pad?@"Move the cursor with the left stick or D-pad. Use Select to click. Esc quits the game.":@"Left click always selects or taps. Esc quits the game. Right and middle mouse buttons can be assigned.";
}
-(void)selectMode:(NSSegmentedControl *)sender{
    self.draft[@"controller"]=@(sender.selectedSegment==1);
    [self refresh];
}
-(void)assign:(NSPopUpButton *)menu{
    assignBinding(self.draft,menu.tag,menu.titleOfSelectedItem);
    [self refresh];
}
-(void)reset:(id)sender{
    NSString *key=profileKey(self.draft);
    self.draft[key]=defaultsForInput()[key];
    [self refresh];
}
-(void)finish:(NSButton *)sender{
    if(sender.tag==1){
        [NSUserDefaults.standardUserDefaults setObject:self.draft forKey:@"inputProfile"];
        currentMode.stringValue=modeTitle(self.draft);
    }
    [window endSheet:self.sheet];
}
-(void)present{
    self.draft=[currentProfile() mutableCopy];
    NSRect rect=NSMakeRect(0,0,456,486);
    self.sheet=[[NSWindow alloc]initWithContentRect:rect styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
    self.sheet.appearance=window.appearance;
    self.sheet.backgroundColor=rgb(0x151d29);
    self.sheet.contentView=[[SettingsView alloc]initWithFrame:rect];
    [self text:@"Controls" frame:NSMakeRect(26,18,400,34) size:24];
    self.mode=[NSSegmentedControl segmentedControlWithLabels:@[@"Mouse & Keyboard",@"Controller"] trackingMode:NSSegmentSwitchTrackingSelectOne target:self action:@selector(selectMode:)];
    self.mode.frame=NSMakeRect(24,60,408,32);
    [self.sheet.contentView addSubview:self.mode];
    NSMutableArray *list=[NSMutableArray array];
    NSArray *actions=@[@"Jump",@"Fire",@"Pause / Resume",@"Advance intro",@"Select"];
    for(NSInteger n=0;n<actions.count;n++){
        CGFloat y=112+n*43;
        NSTextField *l=[self text:actions[n] frame:NSMakeRect(28,y+3,180,24) size:15];
        if(n==4)self.selectLabel=l;
        NSPopUpButton *menu=[[NSPopUpButton alloc]initWithFrame:NSMakeRect(214,y,218,30) pullsDown:NO];
        menu.tag=n;menu.target=self;menu.action=@selector(assign:);menu.accessibilityLabel=actions[n];
        [list addObject:menu];[self.sheet.contentView addSubview:menu];
    }
    self.menus=list;
    self.hint=[self text:@"" frame:NSMakeRect(28,332,402,48) size:13];
    self.hint.textColor=rgb(0xb0bbcd);
    NSTextField *info=[self text:@"Choosing an assigned button swaps the two actions." frame:NSMakeRect(28,387,402,32) size:12];
    info.textColor=rgb(0xffbf79);
    for(NSInteger n=0;n<3;n++){
        NSButton *b=[NSButton buttonWithTitle:@[@"Reset defaults",@"Cancel",@"Save"][n] target:self action:n?@selector(finish:):@selector(reset:)];
        b.frame=NSMakeRect(n==0?20:230+(n-1)*105,428,n==0?152:100,34);
        b.tag=n==2?1:0;
        if(n)b.keyEquivalent=n==2?@"\r":@"\033";
        [self.sheet.contentView addSubview:b];
    }
    [self refresh];
    [window beginSheet:self.sheet completionHandler:nil];
}
@end
