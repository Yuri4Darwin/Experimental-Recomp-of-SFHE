#import "../air/metal.m"
#include <assert.h>

int main(void) {
    @autoreleasepool {
        void *surface = air_open();
        assert(surface);
        CAMetalLayer *layer = [CAMetalLayer layer];
        layer.device = (__bridge id<MTLDevice>)air_display_device(surface);
        layer.framebufferOnly = NO;
        layer.frame = CGRectMake(0,0,320,240);
        assert(air_configure(surface, 320, 240, 0));
        for (int i=0; i<12; ++i) {
            layer.drawableSize = CGSizeMake(640,480);
            assert(air_clear(surface, 0,0,0,1,1,0,1));
            assert(air_render(surface, 1));
            int result = air_present(surface, (__bridge void *)layer);
            if (result != 1 || layer.drawableSize.width != 320 || layer.drawableSize.height != 240) {
                fprintf(stderr, "Resize failed with status %d\n", result);
                return 1;
            }
        }
        air_close(surface);
        puts("Metal resize recovery passed");
    }
}
