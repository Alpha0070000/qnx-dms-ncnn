"""Eye-patch appearance features and classifiers, independent of EAR geometry.

Inputs are supplied eye crops, not full faces. This module does not establish
eye localization, blink timing or QNX runtime support. Trained weights stay
local under the source-data usage terms; JSON avoids executable pickle files.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from skimage.feature import hog


def resized_bgr(image):
    if image is None or image.ndim != 3 or image.shape[2] != 3 or min(image.shape[:2])<=0 or image.dtype!=np.uint8:
        raise ValueError('Expected a nonempty uint8 HxWx3 BGR eye image')
    return cv2.resize(image,(32,32),interpolation=cv2.INTER_AREA if min(image.shape[:2])>=32 else cv2.INTER_LINEAR)


def features(images,kind,equalize):
    result=[]
    for image in images:
        gray=cv2.cvtColor(resized_bgr(image),cv2.COLOR_BGR2GRAY)
        if equalize:gray=cv2.equalizeHist(gray)
        if kind=='pixels':value=gray.astype(np.float32).reshape(-1)/255.
        elif kind=='hog':
            value=hog(gray,orientations=9,pixels_per_cell=(8,8),cells_per_block=(2,2),block_norm='L2-Hys',feature_vector=True)
        else:raise ValueError(f'Unknown feature {kind}')
        result.append(value)
    return np.asarray(result,dtype=np.float32)


def appearance_probability(images,model):
    x=features(images,model['feature'],model['equalize'])
    margin=x@np.asarray(model['coefficient'],dtype=np.float64)+model['intercept']
    return 1/(1+np.exp(-np.clip(margin,-50,50)))


class IntelEye:
    def __init__(self,path):
        import onnxruntime as ort
        opt=ort.SessionOptions();opt.intra_op_num_threads=1;opt.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(path),sess_options=opt,providers=['CPUExecutionProvider'])
        self.input=self.session.get_inputs()[0].name

    def probabilities(self,images):
        values=[]
        for image in images:
            x=(resized_bgr(image).astype(np.float32)-127.)/255.
            x=np.transpose(x,(2,0,1))[None]
            prediction=self.session.run(None,{self.input:x})[0].reshape(-1)
            if len(prediction)!=2 or not np.isfinite(prediction).all():raise ValueError('Invalid official model output')
            values.append(float(prediction[0]))  # Official gaze demo: index 1 larger => open; index 0 => closed.
        return np.asarray(values)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--model',type=Path)
    group.add_argument('--intel-onnx',type=Path)
    args=p.parse_args()
    image=cv2.imread(str(args.image),cv2.IMREAD_COLOR)
    probability=(IntelEye(args.intel_onnx).probabilities([image])[0] if args.intel_onnx
                 else appearance_probability([image],json.loads(args.model.read_text()))[0])
    print(json.dumps({'closed_probability':float(probability),'eye_state':'closed' if probability>=.5 else 'open',
                      'scope':'supplied eye-patch classification only'}))


if __name__=='__main__':main()
