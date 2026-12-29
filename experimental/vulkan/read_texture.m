// Test helper. Read a shared Metal atlas without writing game assets to disk.
#import <Metal/Metal.h>
int atlas_pixels(void *handle, uint8_t *rgba, NSUInteger capacity, unsigned *size) {
    id<MTLTexture> tex = (__bridge id<MTLTexture>)handle;
    if (!tex || tex.pixelFormat != MTLPixelFormatBGRA8Unorm ||
        tex.storageMode != MTLStorageModeShared || tex.width*tex.height > capacity/4) return 0;
    [tex getBytes:rgba bytesPerRow:tex.width*4 fromRegion:MTLRegionMake2D(0,0,tex.width,tex.height) mipmapLevel:0];
    size[0] = (unsigned)tex.width;
    size[1] = (unsigned)tex.height;
    for (NSUInteger i=0; i<tex.width*tex.height*4; i+=4) {
        uint8_t blue = rgba[i];
        rgba[i] = rgba[i+2];
        rgba[i+2] = blue;
    }
    return 1;
}
