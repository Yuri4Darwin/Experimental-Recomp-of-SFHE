#import <QuartzCore/QuartzCore.h>

@interface BadgeText:CATextLayer
@end
@implementation BadgeText
-(void)drawInContext:(CGContextRef)context {
    CGContextSaveGState(context);
    CGContextTranslateCTM(context,0,6);
    [super drawInContext:context];
    CGContextRestoreGState(context);
}
@end
static CATextLayer *counter;
static double since;
static unsigned frames;
static BOOL enabled(const char *key){
    const char *value=getenv(key);
    return value && !strcmp(value,"1");
}
static CATextLayer *badge(CALayer *root, CGRect frame, NSString *text){
    CATextLayer *label=[BadgeText layer];
    label.frame=frame;
    label.contentsScale=2;
    label.backgroundColor=[NSColor colorWithWhite:0.03 alpha:0.78].CGColor;
    label.cornerRadius=9;
    label.foregroundColor=NSColor.whiteColor.CGColor;
    label.font=(__bridge CFTypeRef)[NSFont monospacedSystemFontOfSize:12 weight:NSFontWeightSemibold];
    label.fontSize=12;
    label.alignmentMode=kCAAlignmentCenter;
    label.string=text;
    [root addSublayer:label];
    return label;
}
static void setupOverlay(CALayer *root){
    counter=nil;
    CGFloat w=root.bounds.size.width,h=root.bounds.size.height;
    if(enabled("EXTRACTION_CREDIT")){
        CATextLayer *credit=badge(root,CGRectMake(76,h-37,210,28),@"    recomp by Yuri4Darwin");
        credit.autoresizingMask=kCALayerMaxXMargin|kCALayerMinYMargin;

        NSString *file=[NSBundle.mainBundle pathForResource:@"avatar" ofType:@"jpg"];
        NSImage *photo=file?[[NSImage alloc] initWithContentsOfFile:file]:nil;
        if(photo){
            CALayer *icon=[CALayer layer];
            icon.contents=(__bridge id)[photo CGImageForProposedRect:NULL context:nil hints:nil];
            icon.frame=CGRectMake(5,3,22,22);
            icon.cornerRadius=11;icon.masksToBounds=YES;
            [credit addSublayer:icon];
        }
    }
    if(enabled("EXTRACTION_FPS")){
        counter=badge(root,CGRectMake(w-98,h-37,88,28),@"-- FPS");
        counter.autoresizingMask=kCALayerMinXMargin|kCALayerMinYMargin;
        counter.foregroundColor=[NSColor colorWithSRGBRed:0.49 green:1 blue:0.79 alpha:1].CGColor;
        frames=0;since=0;
    }
}
static void countFrame(void){
    if(!counter)return;
    double now=CACurrentMediaTime();
    if(!since){since=now;return;}
    frames++;
    if(now-since>=0.5){
        counter.string=[NSString stringWithFormat:@"%.1f FPS",frames/(now-since)];
        since=now;frames=0;
    }
}
