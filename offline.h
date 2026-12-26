void game_offline(int page) {
    @autoreleasepool {
        NSAlert *alert=[NSAlert new];
        alert.messageText=page==3 ? @"Online service unavailable" : page==2 ? @"Gift is unavailable" : page==1 ? @"News is unavailable" : @"Games is unavailable";
        alert.informativeText=@"This online feature is unavailable in this build. You can continue playing offline.";
        [alert addButtonWithTitle:@"Back to menu"];
        [alert runModal];
    }
}
