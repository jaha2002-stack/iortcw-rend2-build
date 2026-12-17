#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "tr_forest_shadow_grid.inc"

static double project(float relativeMin, float relativeMax, float origin, double worldPoint, int resolution)
{
    return ((worldPoint - origin - relativeMin) / ((double)relativeMax - relativeMin)) * resolution;
}

static void checkAxis(float initialOrigin, int resolution)
{
    const float min = -160.0f, max = 367.0f, quantum = 20.0f;
    const double step = ceil((max - min) / quantum) * quantum / (resolution - 8);
    double initial = 0.0;
    for (int i = -40; i <= 40; ++i) {
        float snappedMin = min, snappedMax = max;
        float origin = (float)(initialOrigin + i * step / 10.0);
        R_SnapForestShadowAxis(&snappedMin, &snappedMax, origin, quantum, resolution);
        assert(min - snappedMin >= 2.99 * step);
        assert(snappedMax - max >= 3.99 * step);
        assert(fabs(((double)snappedMax - snappedMin) - resolution * step) < .0002);
        double projected = project(snappedMin, snappedMax, origin, initialOrigin + 40.0, resolution);
        if (i == -40)
            initial = projected;
        double delta = projected - initial;
        assert(fabs(delta - round(delta)) < .012);
    }
}

int main(void)
{
    checkAxis(-5790.0f, 2048);
    checkAxis(5790.0f, 2048);
    checkAxis(-5790.0f, 256);
    puts("PASS world-space texel phase and PCF guard coverage for both camera directions.");
}
