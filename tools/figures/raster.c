/* What every pixel shows, seen without perspective: the nearest triangle's number (or, for
   the body, the number its skin has in the atlas) and how far away it is. Built and called by
   raster.py. Blender's own renderer gives the same picture in 100 times the time. */

#include <math.h>
#include <stdint.h>

static float edge(const float *a, const float *b, float x, float y) {
    return (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]);
}

/* points: x, y in pixels and depth; corners: 3 a triangle; layout: u, v of every corner, or
   NULL to use `number`. */
void raster(const float *points, const int32_t *corners, const float *layout, int64_t triangles,
            const uint8_t *atlas, int size, int number, int width, int height,
            float *depth, uint8_t *what) {
    for (int64_t t = 0; t < triangles; t++) {
        const float *a = points + 3 * corners[3 * t], *b = points + 3 * corners[3 * t + 1],
                    *c = points + 3 * corners[3 * t + 2];
        float area = edge(a, b, c[0], c[1]);
        if (area == 0) continue;
        int x0 = (int)ceilf(fminf(a[0], fminf(b[0], c[0])) - 0.5f);
        int x1 = (int)floorf(fmaxf(a[0], fmaxf(b[0], c[0])) - 0.5f);
        int y0 = (int)ceilf(fminf(a[1], fminf(b[1], c[1])) - 0.5f);
        int y1 = (int)floorf(fmaxf(a[1], fmaxf(b[1], c[1])) - 0.5f);
        if (x0 < 0) x0 = 0;
        if (y0 < 0) y0 = 0;
        if (x1 >= width) x1 = width - 1;
        if (y1 >= height) y1 = height - 1;
        for (int y = y0; y <= y1; y++)
            for (int x = x0; x <= x1; x++) {
                float px = x + 0.5f, py = y + 0.5f;
                float u = edge(b, c, px, py) / area, v = edge(c, a, px, py) / area;
                float w = 1 - u - v;
                if (u < -1e-5f || v < -1e-5f || w < -1e-5f) continue;
                float z = u * a[2] + v * b[2] + w * c[2];
                int64_t at = (int64_t)y * width + x;
                if (z >= depth[at]) continue;
                depth[at] = z;
                if (layout) {
                    const float *l = layout + 6 * t;
                    int i = (int)((u * l[0] + v * l[2] + w * l[4]) * size);
                    int j = (int)((u * l[1] + v * l[3] + w * l[5]) * size);
                    i = i < 0 ? 0 : i >= size ? size - 1 : i;
                    j = j < 0 ? 0 : j >= size ? size - 1 : j;
                    what[at] = atlas[(int64_t)j * size + i];
                } else
                    what[at] = (uint8_t)number;
            }
    }
}
