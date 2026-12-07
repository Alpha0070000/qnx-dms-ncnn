#pragma once

#include "ultraface_rfb320.h"

#include <array>
#include <cmath>

struct Point
{
    float x;
    float y;
};

using Landmarks = std::array<Point, 98>;

// WFLW zero-based eye contours, in the subject's left/right convention.
// https://huggingface.co/arthursilvadantas/drowsiness-detection-landmarks
constexpr std::array<int, 6> right_eye = {{60, 61, 63, 64, 65, 67}};
constexpr std::array<int, 6> left_eye = {{72, 71, 69, 68, 75, 73}};

inline float distance(Point a, Point b)
{
    return std::hypot(a.x - b.x, a.y - b.y);
}

inline double eye_aspect_ratio(const Landmarks& points, const std::array<int, 6>& eye)
{
    const float width = distance(points[eye[0]], points[eye[3]]);
    if (width <= 0)
        return NAN;
    return (distance(points[eye[1]], points[eye[5]]) +
            distance(points[eye[2]], points[eye[4]])) / (2 * width);
}

inline bool load_dms_net(ncnn::Net& net, const char* param, const char* bin)
{
    net.opt.use_vulkan_compute = false;
    net.opt.num_threads = 1;
    if (net.load_param(param) == 0 && net.load_model(bin) == 0)
        return true;
    fprintf(stderr, "Cannot load ncnn model %s / %s\n", param, bin);
    return false;
}

inline bool predict_landmarks(const ncnn::Net& net, const unsigned char* pixels,
                              const FaceInfo& face, Landmarks& points, ncnn::Mat& output)
{
    // PFLD camera.py expands the longest box side by 1.1, then zero-pads.
    // The NCNN example uses BGR / 255 with the input_1 and 415 blobs.
    // https://github.com/polarisZhao/PFLD-pytorch
    if (!(face.x1 >= 0 && face.x2 <= in_w && face.x1 < face.x2 &&
          face.y1 >= 0 && face.y2 <= in_h && face.y1 < face.y2))
        return false;

    const int side = std::max(1, static_cast<int>(
        1.1f * std::max(face.x2 - face.x1, face.y2 - face.y1)));
    const int left = static_cast<int>(floorf((face.x1 + face.x2 - side) / 2));
    const int top = static_cast<int>(floorf((face.y1 + face.y2 - side) / 2));
    std::vector<unsigned char> crop(side * side * 3, 0);
    const int x0 = std::max(left, 0);
    const int x1 = std::min(left + side, in_w);
    for (int y = std::max(top, 0); y < std::min(top + side, in_h); ++y)
        memcpy(crop.data() + ((y - top) * side + x0 - left) * 3,
               pixels + (y * in_w + x0) * 3, (x1 - x0) * 3);

    ncnn::Mat input = ncnn::Mat::from_pixels_resize(crop.data(), ncnn::Mat::PIXEL_BGR,
                                                    side, side, 112, 112);
    if (input.empty())
        return false;
    const float norm[3] = {1.f / 255, 1.f / 255, 1.f / 255};
    input.substract_mean_normalize(nullptr, norm);

    {
        ncnn::Extractor extractor = net.create_extractor();
        if (extractor.input("input_1", input) || extractor.extract("415", output) ||
            output.empty() || output.total() != points.size() * 2 || output.elempack != 1 ||
            output.elemsize != sizeof(float))
            return false;
    }
    const float* xy = output;
    for (size_t i = 0; i < points.size(); ++i)
    {
        if (!std::isfinite(xy[2 * i]) || !std::isfinite(xy[2 * i + 1]))
            return false;
        points[i] = {left + side * xy[2 * i], top + side * xy[2 * i + 1]};
    }
    return true;
}

[[noreturn]] inline void finish_dms(int code)
{
    // Keep ncnn outputs scoped to each inference. Skip final Net cleanup on
    // QNX, where the existing standalone tests observed a teardown abort.
    fflush(stdout);
    fflush(stderr);
    _exit(code);
}
