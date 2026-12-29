#import <Metal/Metal.h>
#import <QuartzCore/CAMetalLayer.h>
#import <Foundation/Foundation.h>

@interface AirBatch:NSObject
@property(strong) id<MTLTexture> texture;
@property(strong) id<MTLRenderPipelineState> pipeline;
@property(strong) id<MTLSamplerState> sampler;
@property(strong) NSData *vertices,*indices,*params;
@end
@implementation AirBatch
@end

// Offscreen device. Each instance owns a queue and its attachments.
@interface AirSurface : NSObject
@property(strong) id<MTLDevice> device;
@property(strong) NSMutableDictionary *samplers;
@property(strong) NSMutableArray<AirBatch *> *pending;
@property(strong) NSArray<AirBatch *> *previous;
@property(strong) id<MTLBuffer> stream;
@property MTLClearColor background;
@property BOOL clearColor,partial,windowed,verifyUploads;

@property(strong) id<MTLCommandQueue> queue;
@property(strong) id<MTLTexture> color;
@property(strong) id<MTLTexture> depth;
@property(strong) id<MTLRenderPipelineState> quads, opaqueQuads;
@end
@implementation AirSurface
@end

void *air_open(void) {
 @autoreleasepool {
    AirSurface *s=[AirSurface new];
    s.samplers=[NSMutableDictionary dictionary];s.pending=[NSMutableArray array];
    const char *verify=getenv("SFHE_VERIFY_UPLOADS");
    s.verifyUploads=verify && !strcmp(verify,"1");
    s.device=MTLCreateSystemDefaultDevice();
    s.queue=[s.device newCommandQueue];
    return s.queue ? (__bridge_retained void *)s : NULL;
 }
}
void air_close(void *ptr) { if(ptr) CFRelease(ptr); }

// Select the display format before allocating attachments or pipelines.
void *air_display_device(void *ptr){
    AirSurface *s=(__bridge AirSurface *)ptr;
    if(!s || s.color)return NULL;
    s.windowed=YES;
    return (__bridge void *)s.device;
}
int air_present(void *ptr,void *layer){
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    CAMetalLayer *screen=(__bridge CAMetalLayer *)layer;
    if(!s.windowed || !screen || !s.color || screen.device!=s.device)return 0;
    if(screen.framebufferOnly || screen.pixelFormat!=s.color.pixelFormat)return 0;
    // Keep the game resolution fixed when window or display scaling changes.
    CGSize target=CGSizeMake(s.color.width,s.color.height);
    if(!CGSizeEqualToSize(screen.drawableSize,target))screen.drawableSize=target;
    id<CAMetalDrawable> frame=[screen nextDrawable];
    if(!frame)return 2;
    if(frame.texture.pixelFormat!=s.color.pixelFormat)return 0;
    // A drawable queued before the resize can still have the old dimensions.
    if(frame.texture.width!=s.color.width || frame.texture.height!=s.color.height)return 2;
    // The same queue orders the copy before the next write to the color target.
    id<MTLCommandBuffer> cb=[s.queue commandBuffer];
    id<MTLBlitCommandEncoder> blit=[cb blitCommandEncoder];
    if(!blit)return 0;
    [blit copyFromTexture:s.color toTexture:frame.texture];
    [blit endEncoding];
    [cb presentDrawable:frame];
    [cb commit];
    return 1;
 }
}

int air_configure(void *ptr,unsigned w,unsigned h,int depth) {
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    if(!s || !w || !h || w>2048 || h>2048) return 0;
    MTLTextureDescriptor *d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:(s.windowed?MTLPixelFormatBGRA8Unorm:MTLPixelFormatRGBA8Unorm) width:w height:h mipmapped:NO];
    d.usage=MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
    d.storageMode=s.windowed?MTLStorageModePrivate:MTLStorageModeShared;
    id<MTLTexture> color=[s.device newTextureWithDescriptor:d], ds=nil;
    if(depth){
        d.storageMode=MTLStorageModePrivate;
        d.pixelFormat=MTLPixelFormatDepth32Float_Stencil8;
        d.usage=MTLTextureUsageRenderTarget;
        ds=[s.device newTextureWithDescriptor:d];
    }
    if(!color || (depth && !ds)) return 0;
    [s.pending removeAllObjects];s.previous=nil;s.clearColor=NO;s.partial=NO;
    s.color=color;s.depth=ds;
    return 1;
 }
}

int air_render(void *ptr,double fraction);
int air_clear(void *ptr,double r,double g,double b,double a,double z,unsigned stencil,unsigned mask) {
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    if (!s.color || mask>7 || !mask) return 0;
    if(s.pending.count && !air_render(ptr,1.))return 0;
    if(!s.depth && (mask&1)){
        s.background=MTLClearColorMake(r,g,b,a);
        s.clearColor=YES;
        return 1;
    }
    if(s.clearColor && !air_render(ptr,1.))return 0;
    MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
    pass.colorAttachments[0].texture=s.color;
    pass.colorAttachments[0].loadAction=mask&1 ? MTLLoadActionClear : MTLLoadActionLoad;
    pass.colorAttachments[0].clearColor=MTLClearColorMake(r,g,b,a);
    pass.colorAttachments[0].storeAction=MTLStoreActionStore;
    if (s.depth) {
        pass.depthAttachment.texture=s.depth;
        pass.stencilAttachment.texture=s.depth;
        pass.depthAttachment.loadAction=mask&2 ? MTLLoadActionClear : MTLLoadActionLoad;
        pass.stencilAttachment.loadAction=mask&4 ? MTLLoadActionClear : MTLLoadActionLoad;
        pass.depthAttachment.clearDepth=z;pass.stencilAttachment.clearStencil=stencil;
        pass.depthAttachment.storeAction=MTLStoreActionStore;
        pass.stencilAttachment.storeAction=MTLStoreActionStore;
    }
    id<MTLCommandBuffer> cb=[s.queue commandBuffer];
    id<MTLRenderCommandEncoder> enc=[cb renderCommandEncoderWithDescriptor:pass];
    if(!enc) return 0;
    [enc endEncoding];[cb commit];[cb waitUntilCompleted];
    return cb.status==MTLCommandBufferStatusCompleted;
 }
}
int air_read(void *ptr,void *dst,size_t bytes) {
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    if(s.windowed)return 0;
    if(!s.partial && !air_render(ptr,1.))return 0;
    id<MTLTexture> t=s.color;
    if(!t || !dst || bytes!=t.width*t.height*4) return 0;
    [t getBytes:dst bytesPerRow:t.width*4 fromRegion:MTLRegionMake2D(0,0,t.width,t.height) mipmapLevel:0];
    return 1;
 }
}

#import <ImageIO/ImageIO.h>
void *air_texture(void *ptr,unsigned w,unsigned h) {
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    if(!w || !h || w>2048 || h>2048) return NULL;
    MTLTextureDescriptor *d=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:YES];
    d.usage=MTLTextureUsageShaderRead;
    d.storageMode=MTLStorageModeShared;
    id<MTLTexture> tex=[s.device newTextureWithDescriptor:d];
    return (__bridge_retained void *)tex;
 }
}
int air_upload(void *ptr,void *handle,const void *bytes,size_t size,unsigned level,unsigned logicalW,unsigned logicalH) {
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    id<MTLTexture> tex=(__bridge id<MTLTexture>)handle;
    if (!tex || !s || !size || !bytes) return 0;
    NSData *src=[NSData dataWithBytesNoCopy:(void *)bytes length:size freeWhenDone:NO];
    CGImageSourceRef reader=CGImageSourceCreateWithData((__bridge CFDataRef)src,NULL);
    if (!reader) return 0;
    CGImageRef image=CGImageSourceCreateImageAtIndex(reader,0,NULL);
    CFRelease(reader);
    if (!image) return 0;
    if(level>=tex.mipmapLevelCount){CGImageRelease(image);return 0;}
    NSUInteger w=MAX(1,tex.width>>level),h=MAX(1,tex.height>>level),stride=w*4;
    NSUInteger iw=CGImageGetWidth(image),ih=CGImageGetHeight(image);
    if(logicalW!=tex.width || logicalH!=tex.height || iw>logicalW || ih>logicalH){CGImageRelease(image);return 0;}
    NSMutableData *rgba=[NSMutableData dataWithLength:h*stride];
    CGColorSpaceRef space=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef ctx=CGBitmapContextCreate(rgba.mutableBytes,w,h,8,stride,space,kCGImageAlphaPremultipliedFirst|kCGBitmapByteOrder32Little);
    CGColorSpaceRelease(space);
    if(!ctx){CGImageRelease(image);return 0;}
    CGContextSetInterpolationQuality(ctx,kCGInterpolationHigh);
    CGFloat dw=(CGFloat)iw*w/logicalW,dh=(CGFloat)ih*h/logicalH;
    CGContextDrawImage(ctx,CGRectMake(0,h-dh,dw,dh),image);
    CGContextRelease(ctx);CGImageRelease(image);
    [tex replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:level withBytes:rgba.bytes bytesPerRow:stride];
    // Shared texture writes are synchronous. GPU readback is a diagnostic only.
    if(!s.verifyUploads)return 1;
    NSUInteger pitch=(stride+255)&~(NSUInteger)255;
    id<MTLBuffer> out=[s.device newBufferWithLength:pitch*h options:MTLResourceStorageModeShared];
    if(!out) return 0;
    id<MTLCommandBuffer> cb=[s.queue commandBuffer];
    id<MTLBlitCommandEncoder> blit=[cb blitCommandEncoder];
    if (!blit) return 0;
    [blit copyFromTexture:tex sourceSlice:0 sourceLevel:level sourceOrigin:MTLOriginMake(0,0,0) sourceSize:MTLSizeMake(w,h,1) toBuffer:out destinationOffset:0 destinationBytesPerRow:pitch destinationBytesPerImage:pitch*h];
    [blit endEncoding];[cb commit];[cb waitUntilCompleted];
    if(cb.status!=MTLCommandBufferStatusCompleted)return 0;
    for(NSUInteger i=0;i<h;i++)
        if(memcmp((const char *)rgba.bytes+i*stride,(const char *)out.contents+i*pitch,stride))return 0;
    return 1;
 }
}

// Stage3D QuadBatch layout: xy, premultiplied RGBA, uv.
static id<MTLRenderPipelineState> buildQuads(id<MTLDevice> device, BOOL blend, MTLPixelFormat format) {
    NSString *source=@"#include <metal_stdlib>\nusing namespace metal;\n"
    "struct V { packed_float2 xy; packed_float4 rgba; packed_float2 uv; };"
    "struct Out { float4 position [[position]]; float4 color; float2 uv; };"
    "struct Params {float4x4 projection; float4 alpha; uint mode;};"
    "vertex Out vs(uint i [[vertex_id]],device const V *v [[buffer(0)]],constant Params &p [[buffer(1)]]) {"
    " Out o; o.position=p.projection*float4(float2(v[i].xy),0,1);"
    " o.color=(p.mode==1)?float4(1):float4(v[i].rgba)*p.alpha; o.uv=v[i].uv; return o; }"
    "fragment float4 fs(Out o [[stage_in]],texture2d<float> tex [[texture(0)]],sampler smp [[sampler(0)]],constant Params &p [[buffer(1)]]) {"
    " if(p.mode==0)return o.color;return tex.sample(smp,o.uv)*o.color;}";
    NSError *err=nil;
    id<MTLLibrary> lib=[device newLibraryWithSource:source options:nil error:&err];
    if(!lib){NSLog(@"%@",err);return nil;}
    MTLRenderPipelineDescriptor *d=[MTLRenderPipelineDescriptor new];
    d.vertexFunction=[lib newFunctionWithName:@"vs"];
    d.fragmentFunction=[lib newFunctionWithName:@"fs"];
    MTLRenderPipelineColorAttachmentDescriptor *a=d.colorAttachments[0];
    a.pixelFormat=format;
    a.blendingEnabled=blend;
    a.sourceRGBBlendFactor=a.sourceAlphaBlendFactor=MTLBlendFactorOne;
    a.destinationRGBBlendFactor=a.destinationAlphaBlendFactor=MTLBlendFactorOneMinusSourceAlpha;
    return [device newRenderPipelineStateWithDescriptor:d error:&err];
}
int air_draw(void *ptr,void *texture,const void *vertices,unsigned bytes,const void *indices,unsigned count,const void *params,unsigned options){
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    id<MTLTexture> tex=(__bridge id<MTLTexture>)texture;
    if(!s.color || !vertices || !indices || !params || !count || bytes%32 || count%3)return 0;
    for(unsigned i=0;i<count;i++)if(((const uint16_t*)indices)[i]>=bytes/32)return 0;
    BOOL opaque=((const uint8_t *)params)[84]!=0;
    if(opaque && !s.opaqueQuads)s.opaqueQuads=buildQuads(s.device,NO,s.color.pixelFormat);
    if(!opaque && !s.quads)s.quads=buildQuads(s.device,YES,s.color.pixelFormat);
    id<MTLRenderPipelineState> pipeline=opaque?s.opaqueQuads:s.quads;
    if(!pipeline)return 0;
    NSNumber *key=@(options&0xff100000);
    id<MTLSamplerState> sampler=s.samplers[key];
    if(!sampler){
    MTLSamplerDescriptor *sd=[MTLSamplerDescriptor new];
    sd.minFilter=sd.magFilter=(options>>28)?MTLSamplerMinMagFilterLinear:MTLSamplerMinMagFilterNearest;
    sd.sAddressMode=sd.tAddressMode=(options&0x100000)?MTLSamplerAddressModeRepeat:MTLSamplerAddressModeClampToEdge;
    if(options&0xf000000)sd.mipFilter=(options&0x2000000)?MTLSamplerMipFilterLinear:MTLSamplerMipFilterNearest;
    sampler=[s.device newSamplerStateWithDescriptor:sd];
    if(!sampler)return 0;
    s.samplers[key]=sampler;
    }
    if(bytes>32*65536 || count>1024*1024 || s.pending.count>=4096)return 0;
    AirBatch *batch=[AirBatch new];
    batch.texture=tex;batch.pipeline=pipeline;batch.sampler=sampler;
    batch.vertices=[NSData dataWithBytes:vertices length:bytes];
    batch.indices=[NSData dataWithBytes:indices length:count*2];
    batch.params=[NSData dataWithBytes:params length:96];
    [s.pending addObject:batch];
    return 1;
 }
}

// Blend only corresponding quads. Reject atlas changes, cuts and large jumps.
static void interpolate(float *v,AirBatch *b,AirBatch *old,double t){
    if(!old || b.texture!=old.texture || b.pipeline!=old.pipeline ||
       b.vertices.length!=old.vertices.length || ![b.indices isEqual:old.indices] ||
       memcmp(old.params.bytes,b.params.bytes,64))return;
    const float *prev=old.vertices.bytes;
    NSUInteger n=b.vertices.length/32;
    for(NSUInteger i=0;i<n;i+=4){
        NSUInteger end=MIN(n,i+4);
        // A reflection or a half turn would shrink the sprite to zero.
        BOOL stable=YES;
        for(NSUInteger j=i+1;j<end && stable;j++){
            NSUInteger a=i*8,b=j*8;
            float dot=(v[b]-v[a])*(prev[b]-prev[a])+(v[b+1]-v[a+1])*(prev[b+1]-prev[a+1]);
            if(dot<=0)stable=NO;
        }
        for(NSUInteger j=i;j<end;j++){
            NSUInteger k=j*8;
            if(memcmp(v+k+6,prev+k+6,8) || fabsf(v[k]-prev[k])>96 || fabsf(v[k+1]-prev[k+1])>96){stable=NO;break;}
        }
        if(stable)for(NSUInteger j=i;j<end;j++)for(int d=0;d<2;d++){
            NSUInteger k=j*8+d;v[k]=prev[k]+(v[k]-prev[k])*t;
        }
    }
}
int air_render(void *ptr,double fraction){
 @autoreleasepool {
    AirSurface *s=(__bridge AirSurface *)ptr;
    if(!s.color || !(fraction>0 && fraction<=1))return 0;
    if(!s.pending.count && !s.clearColor)return 1;
    NSUInteger size=0;
    for(AirBatch *b in s.pending){
        size=(size+b.vertices.length+b.indices.length+255)&~(NSUInteger)255;
        if(size>64*1024*1024)return 0;
    }
    if(size>s.stream.length){
        s.stream=[s.device newBufferWithLength:MAX(size,262144) options:MTLResourceStorageModeShared];
        if(!s.stream)return 0;
    }
    MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
    pass.colorAttachments[0].texture=s.color;
    pass.colorAttachments[0].loadAction=s.clearColor?MTLLoadActionClear:MTLLoadActionLoad;
    pass.colorAttachments[0].clearColor=s.background;
    pass.colorAttachments[0].storeAction=MTLStoreActionStore;
    id<MTLCommandBuffer> cb=[s.queue commandBuffer];
    id<MTLRenderCommandEncoder> enc=[cb renderCommandEncoderWithDescriptor:pass];
    if(!enc)return 0;
    NSUInteger offset=0,i=0;
    AirBatch *last=nil;
    [enc setVertexBuffer:s.stream offset:0 atIndex:0];
    for(AirBatch *b in s.pending){
        unsigned char *dst=(unsigned char *)s.stream.contents+offset;
        memcpy(dst,b.vertices.bytes,b.vertices.length);
        if(fraction<1 && i<s.previous.count)interpolate((float *)dst,b,s.previous[i],fraction);
        memcpy(dst+b.vertices.length,b.indices.bytes,b.indices.length);
        if(b.pipeline!=last.pipeline)[enc setRenderPipelineState:b.pipeline];
        if(offset)[enc setVertexBufferOffset:offset atIndex:0];
        if(!last || memcmp(last.params.bytes,b.params.bytes,96)){
            [enc setVertexBytes:b.params.bytes length:96 atIndex:1];
            [enc setFragmentBytes:b.params.bytes length:96 atIndex:1];
        }
        if(b.texture!=last.texture)[enc setFragmentTexture:b.texture atIndex:0];
        if(b.sampler!=last.sampler)[enc setFragmentSamplerState:b.sampler atIndex:0];
        last=b;
        [enc drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:b.indices.length/2 indexType:MTLIndexTypeUInt16 indexBuffer:s.stream indexBufferOffset:offset+b.vertices.length];
        offset=(offset+b.vertices.length+b.indices.length+255)&~(NSUInteger)255;
        i++;
    }
    [enc endEncoding];[cb commit];[cb waitUntilCompleted];
    if(cb.status!=MTLCommandBufferStatusCompleted)return 0;
    s.partial=fraction<1;
    if(!s.partial){
        s.previous=[s.pending copy];[s.pending removeAllObjects];s.clearColor=NO;
    }
    return 1;
 }
}

#import <CoreText/CoreText.h>
int air_text(const char *text,const char *name,double size,unsigned color,int style,int align,
             double width,double *metrics,unsigned char *pixels,unsigned w,unsigned h,double dx,double dy){
 @autoreleasepool {
    if(!text || !name || !(size>0 && size<=512) || !(width>4 && width<=4096) || w>4096 || h>4096)return 0;
    CTFontRef font=CTFontCreateWithName((__bridge CFStringRef)@(name),size,NULL);
    if(!font)return 0;
    CTFontSymbolicTraits traits=(style&1?kCTFontBoldTrait:0)|(style&2?kCTFontItalicTrait:0);
    if(traits){
        CTFontRef styled=CTFontCreateCopyWithSymbolicTraits(font,size,NULL,traits,traits);
        if(styled){CFRelease(font);font=styled;}
    }
    CTTextAlignment alignment=align==1?kCTTextAlignmentCenter:align==2?kCTTextAlignmentRight:kCTTextAlignmentLeft;
    CTParagraphStyleSetting setting={kCTParagraphStyleSpecifierAlignment,sizeof(alignment),&alignment};
    CTParagraphStyleRef para=CTParagraphStyleCreate(&setting,1);
    CGColorRef fg=CGColorCreateSRGB((color>>16&255)/255.,(color>>8&255)/255.,(color&255)/255.,1);
    NSDictionary *attrs=@{(__bridge NSString*)kCTFontAttributeName:(__bridge id)font,
        (__bridge NSString*)kCTForegroundColorAttributeName:(__bridge id)fg,
        (__bridge NSString*)kCTParagraphStyleAttributeName:(__bridge id)para};
    NSAttributedString *value=[[NSAttributedString alloc] initWithString:@(text) attributes:attrs];
    CFRelease(font);CFRelease(para);CGColorRelease(fg);
    CTFramesetterRef fs=CTFramesetterCreateWithAttributedString((__bridge CFAttributedStringRef)value);
    CGSize measured=CTFramesetterSuggestFrameSizeWithConstraints(fs,CFRangeMake(0,0),NULL,CGSizeMake(width-4,CGFLOAT_MAX),NULL);
    metrics[0]=measured.width;metrics[1]=measured.height;
    if(pixels){
        CGColorSpaceRef space=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        CGContextRef context=CGBitmapContextCreate(pixels,w,h,8,w*4,space,(CGBitmapInfo)kCGImageAlphaPremultipliedLast);
        CGColorSpaceRelease(space);
        if(!context){CFRelease(fs);return 0;}
        CGFloat height=ceil(measured.height)+8;
        CGPathRef path=CGPathCreateWithRect(CGRectMake(dx+2,h-dy-2-height,width-4,height),NULL);
        CTFrameRef frame=CTFramesetterCreateFrame(fs,CFRangeMake(0,0),path,NULL);
        CTFrameDraw(frame,context);
        CGPathRelease(path);CFRelease(frame);CGContextRelease(context);
    }
    CFRelease(fs);return 1;
 }
}
