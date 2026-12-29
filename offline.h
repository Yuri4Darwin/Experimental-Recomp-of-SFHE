void game_offline(int page) {
    @autoreleasepool {
        NSAlert *alert=[NSAlert new];
        alert.messageText=page==3 ? @"Online service unavailable" : page==2 ? @"Gift is unavailable" : page==1 ? @"News is unavailable" : @"Games is unavailable";
        alert.informativeText=@"This online feature is unavailable in this build. You can continue playing offline.";
        if (page == 4) {
            alert.messageText = @"Content unavailable";
            alert.informativeText = @"This entry is marked Coming Soon in the original game.";
        } else if (page == 5) {
            alert.messageText = @"Store unavailable";
            alert.informativeText = @"App Store purchases and restores are unavailable in this offline build.";
        }
        [alert addButtonWithTitle:page >= 4 ? @"Back" : @"Back to menu"];
        [alert runModal];
    }
}
