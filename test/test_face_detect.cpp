#include "ultraface_rfb320.h"

int main(int argc, char** argv)
{
    if (argc != 4)
    {
        fprintf(stderr, "Usage: %s <bin> <param> <raw_bgr_320x240>\n", argv[0]);
        return -1;
    }

    const float mean_vals[3] = {127, 127, 127};
    const float norm_vals[3] = {1.0f / 128, 1.0f / 128, 1.0f / 128};
    const float center_variance = 0.1f;
    const float size_variance = 0.2f;
    const float score_threshold = 0.7f;
    const float iou_threshold = 0.3f;

    const auto priors = face_priors();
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
