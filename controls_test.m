#import <AppKit/AppKit.h>
#import "controls.h"
#include <assert.h>
int main(void){
 @autoreleasepool{
    NSDictionary *d=defaultsForInput();
    assert(validInput(d));
    assert(!validInput(@{}));
    NSMutableDictionary *draft=[d mutableCopy];
    assignBinding(draft,0,@"X");
    assert([draft[@"keyboard"][0] isEqual:@"X"]);
    assert([draft[@"keyboard"][1] isEqual:@"Z"]);
    draft[@"controller"]=@YES;
    assignBinding(draft,1,@"A / Cross");
    assert([draft[@"gamepad"][0] isEqual:@"RT / R2"]);
    assert([draft[@"keyboard"][0] isEqual:@"X"]);
    assert([decodeInput(encodeInput(draft)) isEqual:draft]);
    assert([decodeInput(@"bad") isEqual:d]);
    draft[@"keyboard"]=@[@"X",@"X",@"P",@"Space"];
    assert(!validInput(draft));
    assert([keyName(49,@" ") isEqual:@"Space"]);
    assert([keyName(123,@"") isEqual:@"Left"]);
    assert([keyName(0,@"a") isEqual:@"A"]);
    assert(!keyName(53,@""));
    puts("Profiles, swap, key names and validation OK");
 }
}
