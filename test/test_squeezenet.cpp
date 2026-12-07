// Minimal ncnn SqueezeNet inference test for QNX x86_64.
// No OpenCV: reads a raw 227x227x3 BGR image and the SqueezeNet param/bin,
// runs inference, prints top-1 class/score and measured latency.
#include "net.h"

#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <unistd.h>
#include <vector>

static int read_raw_bgr(const char* path, unsigned char* buf, int size)
{
    FILE* fp = fopen(path, "rb");
    if (!fp)
        return -1;
    size_t n = fread(buf, 1, size, fp);
    fclose(fp);
    return (n == (size_t)size) ? 0 : -1;
}

int main(int argc, char** argv)
{
    if (argc != 4)
    {
        fprintf(stderr, "Usage: %s <param> <bin> <raw_bgr_227x227>\n", argv[0]);
        return -1;
    }

    const int w = 227;
    const int h = 227;
    const int c = 3;
    std::vector<unsigned char> pixels(w * h * c);
    if (read_raw_bgr(argv[3], pixels.data(), w * h * c) != 0)
    {
        fprintf(stderr, "read raw image failed: %s\n", argv[3]);
        return -1;
    }

    // KNOWN EXIT-STAGE ISSUE (QNX-specific ncnn runtime bug):
    // The Mat returned by Extractor::extract() shares memory with the net's
    // internal blob. Its destructor (refcount release) aborts on QNX 8.0.
    // We keep inference Mats in a nested scope (this also avoids ncnn's
    // "pool allocator destroyed too early" when clearing the net too soon),
    // print everything, flush, then _exit(0) to skip the aborting destructors.
    // Inference results are NOT affected: they are fully printed before _exit.
    {
        ncnn::Net net;
        net.opt.use_vulkan_compute = false;
        net.opt.num_threads = 1;

        if (net.load_param(argv[1]))
        {
            fprintf(stderr, "load_param failed: %s\n", argv[1]);
            return -1;
        }
        if (net.load_model(argv[2]))
        {
            fprintf(stderr, "load_model failed: %s\n", argv[2]);
            return -1;
        }

        {
            ncnn::Mat in = ncnn::Mat::from_pixels(pixels.data(), ncnn::Mat::PIXEL_BGR, w, h);
            const float mean_vals[3] = {104.f, 117.f, 123.f};
            in.substract_mean_normalize(mean_vals, 0);

            ncnn::Extractor ex = net.create_extractor();
            ex.input("data", in);
            ncnn::Mat out;
            if (ex.extract("prob", out) != 0)
            {
                fprintf(stderr, "extract prob failed\n");
                return -1;
            }

            int top1 = 0;
            float top1_score = out[0];
            for (int j = 1; j < out.w; j++)
            {
                if (out[j] > top1_score)
                {
                    top1_score = out[j];
                    top1 = j;
                }
            }
            printf("prob_size = %d\n", out.w);
            printf("top1_class = %d\n", top1);
            printf("top1_score = %f\n", top1_score);
            fflush(stdout);

            const int warmup = 1;
            const int runs = 3;
            for (int i = 0; i < warmup; i++)
            {
                ncnn::Extractor e = net.create_extractor();
                e.input("data", in);
                e.extract("prob", out);
            }

            struct timespec t0, t1;
            clock_gettime(CLOCK_MONOTONIC, &t0);
            for (int i = 0; i < runs; i++)
            {
                ncnn::Extractor e = net.create_extractor();
                e.input("data", in);
                e.extract("prob", out);
            }
            clock_gettime(CLOCK_MONOTONIC, &t1);

            double total_ms = (t1.tv_sec - t0.tv_sec) * 1000.0 + (t1.tv_nsec - t0.tv_nsec) / 1e6;
            printf("avg_latency_ms = %.3f (over %d runs)\n", total_ms / runs, runs);
            fflush(stdout);
            fflush(stderr);
            _exit(0);
        }
    }
}
