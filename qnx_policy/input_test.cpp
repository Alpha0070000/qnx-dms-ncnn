#include "input.hpp"
#include "json_frame.hpp"
#include <iostream>
#include <limits>
int main(){
    try{
        std::string base="{\"frame\":0,\"timestamp_s\":0,\"eye_state\":\"open\",\"blink_count\":0,\"head_move\":null,\"face_box\":[1,2,3,4],\"ear\":0.31}";
        auto f=dms::json_frame(base);if(f.index||f.eye||f.move!=-1)throw std::runtime_error("valid frame");
        std::vector<std::string> invalid={"", "[]", "{}", base+"junk",base.substr(0,base.size()-1)+",\"frame\":1}","{\"frame\":NaN}","{\"frame\":01}","{\"frame\":1e999}","{\"frame\":0,\"timestamp_s\":0,\"eye_state\":\"open\",\"blink_count\":0,\"head_move\":-2}"};
        for(const auto& s:invalid){bool rejected=false;try{dms::json_frame(s);}catch(const std::exception&){rejected=true;}if(!rejected)throw std::runtime_error("accepted malformed JSON");}
        dms::Config cfg;dms::Policy policy(cfg);policy.update(f);
        bool rejected=false;try{policy.update(f);}catch(const std::exception&){rejected=true;}
        if(!rejected)throw std::runtime_error("accepted duplicate frame");
        for(const auto& token:{std::string("x"),std::string("999999999999999999999999999999")}){
            std::istringstream input(token);rejected=false;
            try{dms::read_frame(input,f);}catch(const std::exception&){rejected=true;}
            if(!rejected)throw std::runtime_error("accepted malformed final token as EOF");
        }
        std::istringstream empty(" \n");if(dms::read_frame(empty,f))throw std::runtime_error("empty stream");
        cfg.baseline=std::numeric_limits<double>::max();cfg.night_advance=-std::numeric_limits<double>::max();
        rejected=false;try{cfg.validate();}catch(const std::exception&){rejected=true;}
        if(!rejected)throw std::runtime_error("accepted overflowing profile");
        std::cout<<"PASS valid_JSON_and_null_motion\nPASS 9_malformed_JSON_inputs\nPASS duplicate_frame_rejected\nPASS malformed_EOF_tokens_and_empty_stream\nPASS overflowing_profile_rejected\nnormal_exit=0\n";return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}
}
