#import "../ui.m"
#include <assert.h>

static int capturedFlags, capturedGold;
void start_job(const char *file, int flags, const char *profile, int gold) {
    capturedGold = gold;
    capturedFlags = flags;
}

int main(void) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0,0,752,488)
            styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
        debugSummary = [NSTextField labelWithString:@""];
        controller = [Controller new];
        playable = YES;
        [controller debug:nil];
        assert(!cheatMask && !debugPanel.health.state && !debugPanel.ammo.state && !debugPanel.missions.state);
        debugPanel.health.state = NSControlStateValueOn;
        NSButton *choice = [NSButton new];
        choice.tag = 0;
        [debugPanel finish:choice];
        assert(!cheatMask);
        debugPanel = [DebugPanel new];
        [debugPanel present];
        assert(!debugPanel.health.state);
        debugPanel.health.state = NSControlStateValueOn;
        debugPanel.missions.state = NSControlStateValueOn;
        choice.tag = 1;
        debugPanel.gold.stringValue = @"-1";
        [debugPanel finish:choice];
        assert(startingGold == -1 && !cheatMask);
        debugPanel.gold.stringValue = @"123456";
        [debugPanel finish:choice];
        assert(cheatMask == 5);
        [controller invoke:nil];
        assert(capturedGold == 123456);
        assert(((capturedFlags >> 3) & 7) == 5);
        puts("Debug defaults, cancel, save and Play flags passed");
    }
}
