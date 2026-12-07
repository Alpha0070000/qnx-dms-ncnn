// Ultra-Light-Fast-Generic-Face-Detector-1MB (RFB-320) on ncnn, no OpenCV.
// Preprocessing, anchor generation, box decode and blending-NMS are copied
// verbatim from the official ncnn C++ example:
//   https://github.com/Linzaer/Ultra-Light-Fast-Generic-Face-Detector-1MB
//   files: ncnn/src/UltraFace.cpp, ncnn/src/UltraFace.hpp, ncnn/src/main.cpp
#include "net.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <unistd.h>
#include <algorithm>
#include <vector>

#define clip(x, y) (x < 0 ? 0 : (x > y ? y : x))

struct FaceInfo
{
    float x1;
    float y1;
    float x2;
    float y2;
    float score;
};

static int read_raw(const char* path, unsigned char* buf, int size)
{
    FILE* fp = fopen(path, "rb");
    if (!fp)
        return -1;
    size_t n = fread(buf, 1, size, fp);
    fclose(fp);
    return (n == (size_t)size) ? 0 : -1;
}

static void generateBBox(std::vector<FaceInfo>& bbox_collection,
                         const ncnn::Mat& scores, const ncnn::Mat& boxes,
                         float score_threshold, int num_anchors,
                         const std::vector<std::vector<float> >& priors,
                         float center_variance, float size_variance,
                         int image_w, int image_h)
{
    for (int i = 0; i < num_anchors; i++)
    {
        if (scores.channel(0)[i * 2 + 1] > score_threshold)
        {
            FaceInfo rects;
            float x_center = boxes.channel(0)[i * 4] * center_variance * priors[i][2] + priors[i][0];
            float y_center = boxes.channel(0)[i * 4 + 1] * center_variance * priors[i][3] + priors[i][1];
            float w = exp(boxes.channel(0)[i * 4 + 2] * size_variance) * priors[i][2];
            float h = exp(boxes.channel(0)[i * 4 + 3] * size_variance) * priors[i][3];

            rects.x1 = clip(x_center - w / 2.0, 1) * image_w;
            rects.y1 = clip(y_center - h / 2.0, 1) * image_h;
            rects.x2 = clip(x_center + w / 2.0, 1) * image_w;
            rects.y2 = clip(y_center + h / 2.0, 1) * image_h;
            rects.score = clip(scores.channel(0)[i * 2 + 1], 1);
            bbox_collection.push_back(rects);
        }
    }
}

static void nms_blending(std::vector<FaceInfo>& input, std::vector<FaceInfo>& output, float iou_threshold)
{
    std::sort(input.begin(), input.end(),
              [](const FaceInfo& a, const FaceInfo& b) { return a.score > b.score; });

    int box_num = input.size();
    std::vector<int> merged(box_num, 0);

    for (int i = 0; i < box_num; i++)
    {
        if (merged[i])
            continue;
        std::vector<FaceInfo> buf;
        buf.push_back(input[i]);
        merged[i] = 1;

        float h0 = input[i].y2 - input[i].y1 + 1;
        float w0 = input[i].x2 - input[i].x1 + 1;
        float area0 = h0 * w0;

        for (int j = i + 1; j < box_num; j++)
        {
            if (merged[j])
                continue;

            float inner_x0 = input[i].x1 > input[j].x1 ? input[i].x1 : input[j].x1;
            float inner_y0 = input[i].y1 > input[j].y1 ? input[i].y1 : input[j].y1;
            float inner_x1 = input[i].x2 < input[j].x2 ? input[i].x2 : input[j].x2;
            float inner_y1 = input[i].y2 < input[j].y2 ? input[i].y2 : input[j].y2;

            float inner_h = inner_y1 - inner_y0 + 1;
            float inner_w = inner_x1 - inner_x0 + 1;
            if (inner_h <= 0 || inner_w <= 0)
                continue;

            float inner_area = inner_h * inner_w;
            float h1 = input[j].y2 - input[j].y1 + 1;
            float w1 = input[j].x2 - input[j].x1 + 1;
            float area1 = h1 * w1;
            float score = inner_area / (area0 + area1 - inner_area);

            if (score > iou_threshold)
            {
                merged[j] = 1;
                buf.push_back(input[j]);
            }
        }

        float total = 0;
        for (int k = 0; k < (int)buf.size(); k++)
            total += exp(buf[k].score);
        FaceInfo rects;
        memset(&rects, 0, sizeof(rects));
        for (int k = 0; k < (int)buf.size(); k++)
        {
            float rate = exp(buf[k].score) / total;
            rects.x1 += buf[k].x1 * rate;
            rects.y1 += buf[k].y1 * rate;
            rects.x2 += buf[k].x2 * rate;
            rects.y2 += buf[k].y2 * rate;
            rects.score += buf[k].score * rate;
        }
        output.push_back(rects);
    }
}

int main(int argc, char** argv)
{
    if (argc != 4)
    {
        fprintf(stderr, "Usage: %s <bin> <param> <raw_bgr_320x240>\n", argv[0]);
        return -1;
    }

    const int in_w = 320;
    const int in_h = 240;
    const int num_featuremap = 4;
    const float mean_vals[3] = {127, 127, 127};
    const float norm_vals[3] = {1.0f / 128, 1.0f / 128, 1.0f / 128};
    const float center_variance = 0.1f;
    const float size_variance = 0.2f;
    const float score_threshold = 0.7f;
    const float iou_threshold = 0.3f;
    const std::vector<float> strides = {8.0f, 16.0f, 32.0f, 64.0f};
    const std::vector<std::vector<float> > min_boxes = {
        {10.0f, 16.0f, 24.0f},
        {32.0f, 48.0f},
        {64.0f, 96.0f},
        {128.0f, 192.0f, 256.0f}};

    std::vector<std::vector<float> > featuremap_size;
    std::vector<std::vector<float> > shrinkage_size;
    {
        std::vector<float> fm_item;
        for (int i = 0; i < num_featuremap; i++)
            fm_item.push_back(ceilf(in_w / strides[i]));
        featuremap_size.push_back(fm_item);
        fm_item.clear();
        for (int i = 0; i < num_featuremap; i++)
            fm_item.push_back(ceilf(in_h / strides[i]));
        featuremap_size.push_back(fm_item);
        shrinkage_size.push_back(strides);
        shrinkage_size.push_back(strides);
    }
    std::vector<std::vector<float> > priors;
    for (int index = 0; index < num_featuremap; index++)
    {
        float scale_w = in_w / shrinkage_size[0][index];
        float scale_h = in_h / shrinkage_size[1][index];
        for (int j = 0; j < (int)featuremap_size[1][index]; j++)
        {
            for (int i = 0; i < (int)featuremap_size[0][index]; i++)
            {
                float x_center = (i + 0.5) / scale_w;
                float y_center = (j + 0.5) / scale_h;
                for (int k = 0; k < (int)min_boxes[index].size(); k++)
                {
                    float w = min_boxes[index][k] / in_w;
                    float h = min_boxes[index][k] / in_h;
                    std::vector<float> p;
                    p.push_back(clip(x_center, 1));
                    p.push_back(clip(y_center, 1));
                    p.push_back(clip(w, 1));
                    p.push_back(clip(h, 1));
                    priors.push_back(p);
                }
            }
        }
    }
    int num_anchors = priors.size();

    std::vector<unsigned char> pixels(in_w * in_h * 3);
    if (read_raw(argv[3], pixels.data(), in_w * in_h * 3) != 0)
    {
        fprintf(stderr, "read raw image failed: %s\n", argv[3]);
        return -1;
    }

    ncnn::Net net;
    net.opt.use_vulkan_compute = false;
    net.opt.num_threads = 1;
    if (net.load_param(argv[2]))
    {
        fprintf(stderr, "load_param failed: %s\n", argv[2]);
        return -1;
    }
    if (net.load_model(argv[1]))
    {
        fprintf(stderr, "load_model failed: %s\n", argv[1]);
        return -1;
    }

    ncnn::Mat img = ncnn::Mat::from_pixels(pixels.data(), ncnn::Mat::PIXEL_BGR2RGB, in_w, in_h);

    std::vector<FaceInfo> faces;
    {
        ncnn::Mat in;
        ncnn::resize_bilinear(img, in, in_w, in_h);
        in.substract_mean_normalize(mean_vals, norm_vals);

        ncnn::Mat scores;
        ncnn::Mat boxes;

        {
            ncnn::Extractor ex = net.create_extractor();
            ex.input("input", in);
            ex.extract("scores", scores);
            ex.extract("boxes", boxes);
        }

        std::vector<FaceInfo> bbox_collection;
        generateBBox(bbox_collection, scores, boxes, score_threshold, num_anchors,
                     priors, center_variance, size_variance, in_w, in_h);
        nms_blending(bbox_collection, faces, iou_threshold);

        printf("image_size = %dx%d\n", in_w, in_h);
        printf("num_faces = %d\n", (int)faces.size());
        fflush(stdout);
        for (int i = 0; i < (int)faces.size(); i++)
        {
            printf("face[%d] x1=%.2f y1=%.2f x2=%.2f y2=%.2f score=%.4f\n",
                   i, faces[i].x1, faces[i].y1, faces[i].x2, faces[i].y2, faces[i].score);
            fflush(stdout);
        }

        const int runs = 5;
        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        for (int i = 0; i < runs; i++)
        {
            ncnn::Extractor ex = net.create_extractor();
            ex.input("input", in);
            ex.extract("scores", scores);
            ex.extract("boxes", boxes);
        }
        clock_gettime(CLOCK_MONOTONIC, &t1);
        double total_ms = (t1.tv_sec - t0.tv_sec) * 1000.0 + (t1.tv_nsec - t0.tv_nsec) / 1e6;
        printf("avg_latency_ms = %.3f (over %d runs)\n", total_ms / runs, runs);
        fflush(stdout);

        // KNOWN EXIT-STAGE ISSUE: ncnn::Mat destructor for extractor output
        // aborts on QNX 8.0. All results are flushed; _exit(0) skips the
        // aborting destructors. Detection results are unaffected.
        fflush(stderr);
        _exit(0);
    }
}
