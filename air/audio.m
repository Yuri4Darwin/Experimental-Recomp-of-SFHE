#import <AVFoundation/AVFoundation.h>

// Each guest SoundChannel owns a retained player until stop or completion.
void *audio_open(const void *data, size_t length, double offset, int loops) {
    @autoreleasepool {
        NSData *bytes = [NSData dataWithBytes:data length:length];
        AVAudioPlayer *p = [[AVAudioPlayer alloc] initWithData:bytes error:nil];
        if (!p || ![p prepareToPlay]) return NULL;
        p.numberOfLoops = loops;
        p.currentTime = offset/1000.;
        return (__bridge_retained void *)p;
    }
}
void audio_mix(void *handle, float volume, float pan) {
    AVAudioPlayer *p = (__bridge AVAudioPlayer *)handle;
    p.volume = volume;
    p.pan = pan;
}
int audio_start(void *handle) {
    @autoreleasepool { return [(__bridge AVAudioPlayer *)handle play]; }
}
int audio_active(void *handle) { return [(__bridge AVAudioPlayer *)handle isPlaying]; }
void audio_close(void *handle) {
    @autoreleasepool { [(__bridge_transfer AVAudioPlayer *)handle stop]; }
}
void audio_pause(void *handle) {
    @autoreleasepool { [(__bridge AVAudioPlayer *)handle pause]; }
}
