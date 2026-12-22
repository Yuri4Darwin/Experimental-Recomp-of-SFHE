#pragma once
#import <Foundation/Foundation.h>

static inline NSArray *padNames(void){
    return @[@"A / Cross",@"B / Circle",@"X / Square",@"Y / Triangle",
             @"LB / L1",@"RB / R1",@"LT / L2",@"RT / R2",@"Menu / Options"];
}
static inline NSArray *keys(void){
    return [@[@"Space",@"Return",@"Tab",@"Up",@"Down",@"Left",@"Right",@"Right mouse",@"Middle mouse"]
        arrayByAddingObjectsFromArray:[@"A B C D E F G H I J K L M N O P Q R S T U V W X Y Z 0 1 2 3 4 5 6 7 8 9" componentsSeparatedByString:@" "]];
}
static inline NSString *keyName(unsigned code,NSString *chars){
    switch(code){
        case 53:return nil;
        case 49:return @"Space";
        case 36:case 76:return @"Return";
        case 48:return @"Tab";
        case 123:return @"Left";
        case 124:return @"Right";
        case 125:return @"Down";
        case 126:return @"Up";
        default:return chars.length==1?chars.uppercaseString:nil;
    }
}
static inline NSDictionary *defaultsForInput(void){
    return @{@"controller":@NO,@"keyboard":@[@"Z",@"X",@"P",@"Space"],
             @"gamepad":@[@"A / Cross",@"RT / R2",@"Menu / Options",@"Y / Triangle",@"X / Square"]};
}
static inline BOOL validInput(NSDictionary *d){
    if(![d isKindOfClass:NSDictionary.class] || ![d[@"controller"] isKindOfClass:NSNumber.class])return NO;
    for(NSString *profile in @[@"keyboard",@"gamepad"]){
        NSArray *a=d[profile];
        if(![a isKindOfClass:NSArray.class] || a.count!=[defaultsForInput()[profile] count] ||
            [NSSet setWithArray:a].count!=a.count)return NO;
        NSArray *choices=[profile isEqual:@"keyboard"]?keys():padNames();
        for(id value in a)if(![choices containsObject:value])return NO;
    }
    return YES;
}
static inline NSString *profileKey(NSDictionary *d){
    return [d[@"controller"] boolValue]?@"gamepad":@"keyboard";
}
static inline void assignBinding(NSMutableDictionary *d,NSUInteger action,NSString *name){
    NSString *profile=profileKey(d);
    NSMutableArray *bindings=[d[profile] mutableCopy];
    NSUInteger prev=[bindings indexOfObject:name];
    if(prev!=NSNotFound)bindings[prev]=bindings[action];
    bindings[action]=name;
    d[profile]=[bindings copy];
}
static inline NSString *encodeInput(NSDictionary *d){
    return [[NSString alloc]initWithData:[NSJSONSerialization dataWithJSONObject:d options:0 error:nil] encoding:NSUTF8StringEncoding];
}
static inline NSDictionary *decodeInput(NSString *json){
    if(!json.length)return defaultsForInput();
    NSDictionary *d=[NSJSONSerialization JSONObjectWithData:[json dataUsingEncoding:NSUTF8StringEncoding] options:0 error:nil];
    return validInput(d)?d:defaultsForInput();
}
