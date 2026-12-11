#include "pfld_wflw98.h"

namespace
{
constexpr double fps = 5;
constexpr double threshold_fraction = 0.70;

struct Frame
{
    FaceInfo face{};
    bool found = false;
    double ear = NAN;
    double head_move = NAN;
};

double time_ms()
{
    timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return 1000.0 * t.tv_sec + t.tv_nsec / 1e6;
}

double face_area(const FaceInfo& face)
{
    return (face.x2 - face.x1) * (face.y2 - face.y1);
}

bool detect_faces(const ncnn::Net& net, const unsigned char* pixels,
                  const std::vector<std::vector<float>>& priors, std::vector<FaceInfo>& faces,
                  ncnn::Mat& scores, ncnn::Mat& boxes)
{
    const float mean[3] = {127, 127, 127};
    const float norm[3] = {1.f / 128, 1.f / 128, 1.f / 128};
    ncnn::Mat input = ncnn::Mat::from_pixels(pixels, ncnn::Mat::PIXEL_BGR2RGB, in_w, in_h);
    if (input.empty())
        return false;
    input.substract_mean_normalize(mean, norm);

    {
        ncnn::Extractor extractor = net.create_extractor();
        if (extractor.input("input", input) || extractor.extract("scores", scores) ||
            extractor.extract("boxes", boxes) || scores.empty() || boxes.empty() ||
            scores.total() < priors.size() * 2 || boxes.total() < priors.size() * 4)
            return false;
    }
    std::vector<FaceInfo> candidates;
    generateBBox(candidates, scores, boxes, 0.7f, priors.size(), priors, 0.1f, 0.2f, in_w, in_h);
    nms_blending(candidates, faces, 0.3f);
    return true;
}

double median(const std::vector<double>& sorted, size_t first)
{
    const size_t count = sorted.size() - first;
    return (sorted[first + (count - 1) / 2] + sorted[first + count / 2]) / 2;
}

void json_number(FILE* f, double value)
{
    if (std::isfinite(value))
        fprintf(f, "%.6f", value);
    else
        fputs("null", f);
}

bool write_events(const char* path, const std::vector<Frame>& frames, double threshold)
{
    FILE* out = fopen(path, "w");
    if (!out)
    {
        perror(path);
        return false;
    }

    size_t closed = 0, streak = 0, blinks = 0, closure_runs = 0;
    bool seen_open = false, closed_after_open = false;
    for (size_t i = 0; i < frames.size(); ++i)
    {
        const Frame& frame = frames[i];
        const bool valid = std::isfinite(frame.ear) && std::isfinite(threshold);
        const bool is_closed = valid && frame.ear < threshold;
        const char* event = nullptr;
        size_t closure_frames = 0;
        if (is_closed)
        {
            if (!streak)
            {
                ++closure_runs;
                closed_after_open = seen_open;
                event = "closure_start";
            }
            ++streak;
            ++closed;
        }
        else
        {
            if (streak)
            {
                closure_frames = streak;
                if (valid && closed_after_open)
                {
                    ++blinks;
                    event = "blink";
                }
                else
                    event = valid ? "closure_end" : "closure_interrupted";
            }
            streak = 0;
            seen_open = valid;
        }

        fprintf(out, "{\"frame\":%zu,\"timestamp_s\":%.3f,\"ear\":", i, i / fps);
        json_number(out, frame.ear);
        fprintf(out, ",\"eye_state\":\"%s\",\"blink_count\":%zu,\"face_box\":",
                valid ? (is_closed ? "closed" : "open") : "unknown", blinks);
        if (frame.found)
            fprintf(out, "[%.2f,%.2f,%.2f,%.2f]", frame.face.x1, frame.face.y1,
                    frame.face.x2, frame.face.y2);
        else
            fputs("null", out);
        fputs(",\"head_move\":", out);
        json_number(out, frame.head_move);
        if (i + 1 == frames.size() && is_closed)
        {
            fprintf(out, ",\"event\":\"closure_open_at_end\",\"closure_s\":%.3f", streak / fps);
        }
        else if (event)
        {
            fprintf(out, ",\"event\":\"%s\"", event);
            if (closure_frames)
                fprintf(out, ",\"closure_s\":%.3f", closure_frames / fps);
        }
        fputs("}\n", out);
    }

    const bool write_failed = ferror(out);
    if (fclose(out) || write_failed)
    {
        fprintf(stderr, "Could not complete %s\n", path);
        return false;
    }
    printf("closure_runs = %zu\nblink_count = %zu\nclosed_frames = %zu\n",
           closure_runs, blinks, closed);
    printf("sampled_closed_s = %.3f\nsampled_closed_pct_of_clip = %.2f\n",
           closed / fps, 100.0 * closed / frames.size());
    return true;
}

int run(const ncnn::Net& face_net, const ncnn::Net& landmark_net,
        const char* input_path, const char* output_path,
        ncnn::Mat& scores, ncnn::Mat& boxes, ncnn::Mat& landmarks,
        double calibrated_threshold)
{
    FILE* input = fopen(input_path, "rb");
    if (!input)
    {
        perror(input_path);
        return 1;
    }

    const auto priors = face_priors();
    std::vector<unsigned char> pixels(in_w * in_h * 3);
    std::vector<Frame> frames;
    std::vector<double> ears;
    double face_time = 0, landmark_time = 0;
    size_t landmark_runs = 0;
    size_t bytes_read;
    while ((bytes_read = fread(pixels.data(), 1, pixels.size(), input)) == pixels.size())
    {
        std::vector<FaceInfo> faces;
        double start = time_ms();
        if (!detect_faces(face_net, pixels.data(), priors, faces, scores, boxes))
        {
            fprintf(stderr, "RFB inference failed at frame %zu\n", frames.size());
            fclose(input);
            return 1;
        }
        face_time += time_ms() - start;

        Frame frame;
        if (!faces.empty())
        {
            frame.found = true;
            frame.face = *std::max_element(faces.begin(), faces.end(),
                [](const FaceInfo& a, const FaceInfo& b) { return face_area(a) < face_area(b); });
            if (!frames.empty() && frames.back().found)
            {
                const FaceInfo& current = frame.face;
                const FaceInfo& previous = frames.back().face;
                frame.head_move = std::hypot((current.x1 + current.x2 - previous.x1 - previous.x2) / 2,
                                             (current.y1 + current.y2 - previous.y1 - previous.y2) / 2);
            }
            Landmarks points;
            start = time_ms();
            if (!predict_landmarks(landmark_net, pixels.data(), frame.face, points, landmarks))
            {
                fprintf(stderr, "PFLD inference failed at frame %zu\n", frames.size());
                fclose(input);
                return 1;
            }
            landmark_time += time_ms() - start;
            ++landmark_runs;
            frame.ear = (eye_aspect_ratio(points, left_eye) +
                         eye_aspect_ratio(points, right_eye)) / 2;
            if (std::isfinite(frame.ear))
                ears.push_back(frame.ear);
        }
        frames.push_back(frame);
    }

    const bool read_failed = ferror(input);
    fclose(input);
    if (read_failed || bytes_read || frames.empty())
    {
        fprintf(stderr, "Expected at least one complete 320x240 BGR frame; check %s\n", input_path);
        return 1;
    }

    printf("frames = %zu\nfps = %.0f\nvalid_ear_frames = %zu\n", frames.size(), fps, ears.size());
    double threshold = NAN;
    if (!ears.empty())
    {
        std::sort(ears.begin(), ears.end());
        // Most frames should be open. Exclude low-tail candidates from the
        // provisional median, then use the median of the remaining samples.
        const double clip_median = median(ears, 0);
        const auto open = std::lower_bound(ears.begin(), ears.end(), clip_median * threshold_fraction);
        const double open_median = median(ears, open - ears.begin());
        threshold = open_median * threshold_fraction;
        printf("ear_min = %.6f\near_clip_median = %.6f\near_max = %.6f\n",
               ears.front(), clip_median, ears.back());
        printf("ear_open_candidate_frames = %zu\near_open_median = %.6f\near_default_threshold = %.6f\n",
               static_cast<size_t>(ears.end() - open), open_median, threshold);
    }
    if (std::isfinite(calibrated_threshold))
        threshold = calibrated_threshold;
    if (std::isfinite(threshold))
        printf("ear_threshold = %.6f\near_threshold_source = %s\n", threshold,
               std::isfinite(calibrated_threshold) ? "provided calibration" : "open median * 0.70");
    else
        printf("ear_threshold = unavailable\n");

#if defined(__QNXNTO__)
    printf("runtime = QNX 8.0 x86_64 / QEMU TCG (software emulation) / ncnn scalar, 1 thread\n");
#else
    printf("runtime = native host / ncnn, 1 thread; see evaluation manifest for compiler and build flags\n");
#endif
    printf("rfb_avg_frame_ms = %.3f (over %zu frames)\n", face_time / frames.size(), frames.size());
    if (landmark_runs)
        printf("pfld_avg_face_frame_ms = %.3f (over %zu face frames)\n",
               landmark_time / landmark_runs, landmark_runs);
    else
        printf("pfld_avg_face_frame_ms = unavailable\n");

    if (!write_events(output_path, frames, threshold))
        return 1;
    printf("events_file = %s\n", output_path);
    return ears.empty() ? 1 : 0;
}
} // namespace

int main(int argc, char** argv)
{
    if (argc != 7 && argc != 8)
    {
        fprintf(stderr, "Usage: %s RFB.param RFB.bin PFLD.param PFLD.bin frames.bgr events.jsonl [calibrated_ear_threshold]\n", argv[0]);
        return 2;
    }
    if (strcmp(argv[5], argv[6]) == 0)
    {
        fprintf(stderr, "Choose a different path for the JSONL output\n");
        return 2;
    }

    double calibrated_threshold = NAN;
    if (argc == 8)
    {
        char* end;
        calibrated_threshold = strtod(argv[7], &end);
        if (end == argv[7] || *end || !(calibrated_threshold > 0 && calibrated_threshold <= 1))
        {
            fprintf(stderr, "Expected a calibrated EAR threshold in (0, 1]\n");
            return 2;
        }
    }

    ncnn::Net face_net, landmark_net;
    if (!load_dms_net(face_net, argv[1], argv[2]) || !load_dms_net(landmark_net, argv[3], argv[4]))
        return 1;
    // Reuse extracted Mats across frames and release them before the nets.
    ncnn::Mat scores, boxes, landmarks;
    return run(face_net, landmark_net, argv[5], argv[6], scores, boxes, landmarks, calibrated_threshold);
}
