"""Causal eye-appearance blink channel on predicted full-resolution eye crops.

WFLW corner pairs 60/64 and 68/72 follow test/pfld_wflw98.h. No publisher
boxes or landmarks enter this module. Geometry-valid crops are not a claim
that the eye has been anatomically localized correctly.
"""

import json
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np

from eye_presentation import present


class NativeLocalizer:
    def __init__(self,executable,models,width,height,log):
        self.width,self.height=width,height
        self.process=subprocess.Popen([str(executable),*[str(p) for p in models],str(width),str(height)],
                                      stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log)

    def frame(self,image):
        if image.shape!=(self.height,self.width,3) or image.dtype!=np.uint8:raise ValueError('Unexpected frame geometry')
        self.process.stdin.write(np.ascontiguousarray(image).tobytes());self.process.stdin.flush()
        line=self.process.stdout.readline()
        if not line:raise RuntimeError('Native localizer exited without a frame result')
        return json.loads(line)

    def close(self):
        self.process.stdin.close()
        code=self.process.wait(timeout=120)
        self.process.stdout.close()
        if code:raise RuntimeError(f'Native localizer exited {code}')


def eye_crop(image,points,face_box,eye,width_factor,aspect,aligned):
    if points is None or face_box is None:return None,'missing_localization'
    points=np.asarray(points,dtype=np.float64)
    if points.shape!=(98,2) or not np.isfinite(points).all():return None,'invalid_landmarks'
    first,last=((60,64),(68,72))[eye]
    a,b=points[first],points[last]
    if a[0]>b[0]:a,b=b,a
    delta=b-a;span=float(np.linalg.norm(delta));center=(a+b)/2
    if span<4:return None,'eye_span_below_4px'
    x1,y1,x2,y2=face_box
    if not (x1<=center[0]<=x2 and y1<=center[1]<=y2):return None,'eye_center_outside_face'
    axis=delta/span if aligned else np.array([1.,0.])
    vertical=np.array([-axis[1],axis[0]])
    half_width=width_factor*span/2;half_height=half_width*aspect
    corners=np.array([center-half_width*axis-half_height*vertical,
                      center+half_width*axis-half_height*vertical,
                      center-half_width*axis+half_height*vertical,
                      center+half_width*axis+half_height*vertical])
    h,w=image.shape[:2]
    if (corners[:,0]<0).any() or (corners[:,0]>w-1).any() or (corners[:,1]<0).any() or (corners[:,1]>h-1).any():
        return None,'crop_outside_frame'
    matrix=cv2.getAffineTransform(corners[:3].astype(np.float32),np.array([[0,0],[31,0],[0,31]],np.float32))
    return cv2.warpAffine(image,matrix,(32,32),flags=cv2.INTER_LINEAR),'valid'


def ear_from_points(points):
    if points is None:return None
    p=np.asarray(points,dtype=float)
    if p.shape!=(98,2) or not np.isfinite(p).all():return None
    values=[]
    for idx in [[60,61,63,64,65,67],[72,71,69,68,75,73]]:
        q=p[idx];width=np.linalg.norm(q[0]-q[3])
        if width<=0:return None
        values.append(float((np.linalg.norm(q[1]-q[5])+np.linalg.norm(q[2]-q[4]))/(2*width)))
    return float(np.mean(values))


class AppearanceBlink:
    def __init__(self,close_threshold,min_close_s,open_margin=.1,max_close_s=1.,fusion='mean'):
        self.threshold=close_threshold;self.minimum=min_close_s;self.fusion=fusion
        self.open_threshold=close_threshold-open_margin;self.maximum=max_close_s
        self.armed=False;self.start=None;self.blocked=False;self.previous=None;self.count=0

    def update(self,frame,timestamp,probability):
        event=None
        if self.previous is not None and timestamp<=self.previous:raise ValueError('Nonmonotonic timestamps')
        gap=self.previous is not None and timestamp-self.previous>.5
        self.previous=timestamp
        if gap or probability is None or not math.isfinite(probability):
            self.armed=False;self.start=None;self.blocked=False
            if probability is None or not math.isfinite(probability):return dict(eye_state='unknown',blink_count=self.count,blink_event=None)
        state='closed' if probability>=self.threshold else 'open' if probability<=self.open_threshold else 'unknown'
        if self.start is not None:
            start,first=self.start;duration=timestamp-start
            if duration>self.maximum+1e-9:
                self.start=None;self.blocked=True;self.armed=False
            elif probability<=self.open_threshold:
                if duration+1e-9>=self.minimum:
                    self.count+=1;event=[start,timestamp,first,frame]
                self.start=None;self.armed=True
        if self.start is None:
            if probability<=self.open_threshold:
                self.armed=True;self.blocked=False
            elif probability>=self.threshold and self.armed and not self.blocked:
                self.start=(timestamp,frame);self.armed=False
        return dict(eye_state=state,blink_count=self.count,blink_event=event)


def event_row(location,pair,policy,previous_center):
    pair=np.asarray(pair,dtype=np.float32)
    valid=np.isfinite(pair).all()
    probability=float(pair.mean() if policy.fusion=='mean' else pair.min()) if valid else None
    box=location['face_box']
    center=None if box is None else np.array([(box[0]+box[2])/2,(box[1]+box[3])/2])
    movement=float(np.linalg.norm(center-previous_center)) if center is not None and previous_center is not None else None
    result=policy.update(location['frame'],location['timestamp_s'],probability)
    row=dict(frame=location['frame'],timestamp_s=location['timestamp_s'],ear=location['ear'],face_box=box,
             face_count=location['face_count'],head_move=movement,closed_probability=probability,
             eye_probabilities=[float(v) if np.isfinite(v) else None for v in pair],**result)
    return present(row),center


class CornerStabilizer:
    """Causal EMA of crop corners in predicted-face-relative coordinates.

    Only the four crop corners move. Raw EAR/other landmarks remain untouched.
    Reset on missing localization, >0.5s gaps, or box IoU<0.2; no identity model.
    """
    def __init__(self,tau_s):
        self.tau=float(tau_s);self.previous=None;self.box=None;self.normalized=None

    def update(self,points,box,timestamp):
        if points is None or box is None:
            self.previous=self.box=self.normalized=None
            return points
        points=np.asarray(points,dtype=np.float64).copy()
        if self.tau<=0:return points
        if points.shape!=(98,2) or not np.isfinite(points).all():
            self.previous=self.box=self.normalized=None;return None
        b=np.asarray(box,dtype=float);size=b[2:]-b[:2]
        if (size<=0).any():self.previous=self.box=self.normalized=None;return None
        corners=[60,64,68,72];value=(points[corners]-b[:2])/size
        reset=self.previous is None or timestamp-self.previous>.5
        if self.box is not None:
            overlap=np.maximum(0,np.minimum(self.box[2:],b[2:])-np.maximum(self.box[:2],b[:2])).prod()
            union=np.prod(self.box[2:]-self.box[:2])+np.prod(size)-overlap
            reset=reset or union<=0 or overlap/union<.2
        if reset:self.normalized=value
        else:
            dt=timestamp-self.previous
            if dt<=0:raise ValueError('Nonmonotonic localization time')
            alpha=1-math.exp(-dt/self.tau)
            self.normalized=alpha*value+(1-alpha)*self.normalized
        points[corners]=b[:2]+self.normalized*size
        self.previous=timestamp;self.box=b.copy()
        return points


def crop_options(config):
    return {key:config[key] for key in ['width_factor','aspect','aligned']}
