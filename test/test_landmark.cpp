#include "pfld_wflw98.h"

int main(int argc, char** argv)
{
    if (argc != 8)
    {
        fprintf(stderr, "Usage: %s PFLD.param PFLD.bin image.bgr x1 y1 x2 y2\n", argv[0]);
        return 2;
    }
    FaceInfo face{};
    float* coords[] = {&face.x1, &face.y1, &face.x2, &face.y2};
    for (int i = 0; i < 4; ++i)
    {
        char* end;
        *coords[i] = strtof(argv[i + 4], &end);
        if (end == argv[i + 4] || *end)
        {
            fprintf(stderr, "Invalid face box coordinate: %s\n", argv[i + 4]);
            return 2;
        }
    }

    std::vector<unsigned char> pixels(in_w * in_h * 3);
    if (read_raw(argv[3], pixels.data(), pixels.size()))
    {
        fprintf(stderr, "Cannot read 320x240 BGR image: %s\n", argv[3]);
        return 1;
    }

    ncnn::Net net;
    Landmarks points;
    ncnn::Mat output;
    if (!load_dms_net(net, argv[1], argv[2]) || !predict_landmarks(net, pixels.data(), face, points, output))
    {
        fprintf(stderr, "PFLD inference failed\n");
        finish_dms(1);
    }

    printf("image_size = 320x240\nface_box = [%.2f, %.2f, %.2f, %.2f]\n",
           face.x1, face.y1, face.x2, face.y2);
    printf("num_landmarks = %zu\n", points.size());
    for (size_t i = 0; i < points.size(); ++i)
        printf("point[%zu] = (%.2f, %.2f)\n", i, points[i].x, points[i].y);

    for (int first : {60, 68})
    {
        printf("%s_eye:", first == 60 ? "subject_right" : "subject_left");
        for (int i = first; i < first + 8; ++i)
            printf(" %d=(%.2f,%.2f)", i, points[i].x, points[i].y);
        printf("\n");
    }
    printf("ear_right = %.6f\near_left = %.6f\n",
           eye_aspect_ratio(points, right_eye), eye_aspect_ratio(points, left_eye));
    finish_dms(0);
}
