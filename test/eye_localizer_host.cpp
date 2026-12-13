// Host streaming RFB320/PFLD98 localization on full-resolution BGR frames.
// Source boxes/landmarks are never accepted. One output JSON object per input frame.
#include "pfld_wflw98.h"
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

const size_t MAX_TRACK_FACES=3;

static void print_face_values(const FaceInfo& face,const Landmarks& points,bool valid)
{
    printf("[%.6f,%.6f,%.6f,%.6f],\"face_score\":%.6f,\"landmarks\":",face.x1,face.y1,face.x2,face.y2,face.score);
    if(!valid){printf("null");return;}
    printf("[");
    for(size_t i=0;i<98;++i)
        printf("%s[%.6f,%.6f]",i?",":"",points[i].x,points[i].y);
    printf("]");
}

bool full_landmarks(const ncnn::Net& net, const unsigned char* pixels,
                    int width, int height, const FaceInfo& face, Landmarks& points)
{
    const int side=std::max(1,static_cast<int>(1.1f*std::max(face.x2-face.x1,face.y2-face.y1)));
    const int left=static_cast<int>(floorf((face.x1+face.x2-side)/2));
    const int top=static_cast<int>(floorf((face.y1+face.y2-side)/2));
    if(side>2*std::max(width,height))return false;
    std::vector<unsigned char> crop(static_cast<size_t>(side)*side*3,0);
    const int x0=std::max(left,0),x1=std::min(left+side,width);
    if(x1<=x0)return false;
    for(int y=std::max(top,0);y<std::min(top+side,height);++y)
        memcpy(crop.data()+((y-top)*side+x0-left)*3,pixels+(y*width+x0)*3,(x1-x0)*3);
    ncnn::Mat input=ncnn::Mat::from_pixels_resize(crop.data(),ncnn::Mat::PIXEL_BGR,side,side,112,112);
    const float norm[3]={1.f/255,1.f/255,1.f/255};
    input.substract_mean_normalize(nullptr,norm);
    ncnn::Mat output;
    {
        ncnn::Extractor ex=net.create_extractor();
        if(ex.input("input_1",input)||ex.extract("415",output)||output.total()!=196||output.elempack!=1||output.elemsize!=sizeof(float))return false;
    }
    const float* xy=output;
    for(size_t i=0;i<98;++i)
    {
        if(!std::isfinite(xy[2*i])||!std::isfinite(xy[2*i+1]))return false;
        points[i]={left+side*xy[2*i],top+side*xy[2*i+1]};
    }
    return true;
}

int main(int argc,char** argv)
{
    if(argc!=7){fprintf(stderr,"Usage: eye_localizer_host face.param face.bin pfld.param pfld.bin width height < frames.bgr\n");return 2;}
    const int width=atoi(argv[5]),height=atoi(argv[6]);
    if(width<1||height<1||width>8192||height>8192)return 2;
#ifdef _WIN32
    _setmode(_fileno(stdin),_O_BINARY);
#endif
    ncnn::Net detector,landmark;
    if(!load_dms_net(detector,argv[1],argv[2])||!load_dms_net(landmark,argv[3],argv[4]))return 2;
    const auto priors=face_priors();
    const float mean[3]={127,127,127},norm[3]={1.f/128,1.f/128,1.f/128};
    std::vector<unsigned char> pixels(static_cast<size_t>(width)*height*3);
    size_t frame=0;
    while(true)
    {
        const size_t read=fread(pixels.data(),1,pixels.size(),stdin);
        if(read==0&&feof(stdin))break;
        if(read!=pixels.size()){fprintf(stderr,"Truncated BGR frame %zu\n",frame);return 3;}
        ncnn::Mat input=ncnn::Mat::from_pixels_resize(pixels.data(),ncnn::Mat::PIXEL_BGR2RGB,width,height,in_w,in_h);
        input.substract_mean_normalize(mean,norm);
        std::vector<FaceInfo> candidates,faces;
        bool ok=false;
        {
            ncnn::Mat scores,boxes;
            ncnn::Extractor ex=detector.create_extractor();
            if(!ex.input("input",input)&&!ex.extract("scores",scores)&&!ex.extract("boxes",boxes)&&scores.total()>=priors.size()*2&&boxes.total()>=priors.size()*4)
            {
                generateBBox(candidates,scores,boxes,.7f,priors.size(),priors,.1f,.2f,width,height);
                nms_blending(candidates,faces,.3f);ok=true;
            }
        }
        printf("{\"frame\":%zu,\"face_count\":%zu,\"face_box\":",frame,faces.size());
        if(!ok||faces.empty())printf("null,\"landmarks\":null,\"faces\":[]");
        else
        {
            std::stable_sort(faces.begin(),faces.end(),[](const FaceInfo& a,const FaceInfo& b){
                return (a.x2-a.x1)*(a.y2-a.y1)>(b.x2-b.x1)*(b.y2-b.y1);
            });
            const size_t count=std::min(MAX_TRACK_FACES,faces.size());
            for(size_t i=0;i<count;++i)
            {
                Landmarks points;
                const bool valid=full_landmarks(landmark,pixels.data(),width,height,faces[i],points);
                if(i==0)
                {
                    print_face_values(faces[i],points,valid);
                    printf(",\"faces\":[");
                }
                printf("%s{\"face_box\":",i?",":"");
                print_face_values(faces[i],points,valid);
                printf("}");
            }
            printf("]");
        }
        printf("}\n");fflush(stdout);++frame;
    }
    fprintf(stderr,"Processed %zu full-resolution frames; host ncnn scalar/SSE2 one thread; normal exit\n",frame);
    return 0;
}
