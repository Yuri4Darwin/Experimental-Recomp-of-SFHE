#pragma once
#include <stdint.h>

// Same 32-byte vertex and 96-byte parameter blocks as air_draw on Metal.
typedef struct { float xy[2], rgba[4], uv[2]; } AirVertex;
typedef struct { float projection[16], alpha[4]; uint32_t mode, opaque, pad[2]; } AirParams;

// Single offscreen batch. RGBA8 pixels, top row first, premultiplied alpha.
// Returns zero on success, a negative value on failure.
int sfhe_vk_render(const AirVertex *vertices, uint32_t vertex_count,
                   const uint16_t *indices, uint32_t index_count, const AirParams *params,
                   const uint8_t *texture, uint32_t tw, uint32_t th,
                   uint8_t *out, uint32_t width, uint32_t height);
