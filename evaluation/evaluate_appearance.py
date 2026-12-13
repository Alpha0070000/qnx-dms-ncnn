"""Fit appearance models on calibration subjects, freeze, then score new subjects."""

import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent'))
from eye_appearance import IntelEye,appearance_probability,features


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def source_sha(path):return hashlib.sha256(path.read_text(encoding='utf-8').encode()).hexdigest()
def dump(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')


def metrics(labels,probabilities):
    predicted=probabilities>=.5
    actual=labels==1
    tp=int(np.sum(predicted&actual));fp=int(np.sum(predicted&~actual))
    fn=int(np.sum(~predicted&actual));tn=int(np.sum(~predicted&~actual))
    recall=tp/(tp+fn) if tp+fn else None
    specificity=tn/(tn+fp) if tn+fp else None
    return dict(samples=len(labels),closed_samples=int(actual.sum()),tp=tp,fp=fp,fn=fn,tn=tn,
                precision=tp/(tp+fp) if tp+fp else None,recall=recall,specificity=specificity,
                balanced_accuracy=(recall+specificity)/2 if recall is not None and specificity is not None else None,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                f2=5*tp/(5*tp+fp+4*fn) if 5*tp+fp+4*fn else None)


def grouped(labels,probabilities,metadata):
    masks={}
    for domain in ['MRL','RTBENE']:
        masks[domain]=np.array([m['dataset']==domain for m in metadata])
    for field in ['glasses','light','reflection']:
        for value in sorted({m[field] for m in metadata if m['dataset']=='MRL'}):
            masks[f'MRL/{field}={value}']=np.array([m['dataset']=='MRL' and m[field]==value for m in metadata])
    results={name:metrics(labels[mask],probabilities[mask]) for name,mask in masks.items() if mask.any()}
    for domain in ['MRL','RTBENE']:
        for sid in sorted({m['subject'] for m in metadata if m['dataset']==domain}):
            mask=np.array([m['dataset']==domain and m['subject']==sid for m in metadata])
            results[f'{domain}/subject={sid}']=metrics(labels[mask],probabilities[mask])
    return {'pooled':metrics(labels,probabilities),'groups':results}


def selection_key(result):
    groups=result['groups']
    mean_ba=np.mean([groups[d]['balanced_accuracy'] for d in ['MRL','RTBENE']])
    sufficient=[m['balanced_accuracy'] for key,m in groups.items() if '/subject=' not in key
                and m['closed_samples']>=10 and m['samples']-m['closed_samples']>=10]
    return (float(mean_ba),min(sufficient),float(np.mean([groups[d]['f2'] for d in ['MRL','RTBENE']])))


def load(cache,name):
    with np.load(cache/(name+'.npz'),allow_pickle=False) as data:
        x=data['images'];y=data['labels']
    meta=json.loads((cache/(name+'_metadata.json')).read_text())
    if len(x)!=len(y) or len(x)!=len(meta):raise ValueError('Metadata and image cache disagree')
    return x,y,meta


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--stage',choices=['calibration','test'],required=True)
    args=p.parse_args();work=args.work_dir;cache=work/'cache'
    result=ROOT/'evaluation/results/appearance';result.mkdir(parents=True,exist_ok=True)
    model_folder=work/'models';model_folder.mkdir(exist_ok=True)
    frozen_path=result/'frozen.json'
    protocol=ROOT/'evaluation/appearance_protocol.json'
    code=[Path(__file__),ROOT/'agent/eye_appearance.py',ROOT/'evaluation/prepare_appearance.py']
    if args.stage=='calibration':
        x,y,meta=load(cache,'train');vx,vy,vm=load(cache,'validation')
        grid=[];models=[]
        for kind,equalize in itertools.product(['pixels','hog'],[False,True]):
            train_x=features(x,kind,equalize);valid_x=features(vx,kind,equalize)
            scale=StandardScaler().fit(train_x);tx=scale.transform(train_x)
            for c in [.1,1.,10.]:
                fitted=LogisticRegression(C=c,class_weight='balanced',solver='liblinear',max_iter=1000,random_state=487).fit(tx,y)
                # Fold the training-only scaler into the linear decision function.
                coefficient=fitted.coef_[0]/scale.scale_
                intercept=float(fitted.intercept_[0]-np.dot(fitted.coef_[0],scale.mean_/scale.scale_))
                model=dict(feature=kind,equalize=equalize,C=c,coefficient=coefficient.tolist(),intercept=intercept,
                           positive_class='closed',decision_threshold=.5,scope='supplied eye patches only')
                probabilities=appearance_probability(vx,model)
                if not np.allclose(probabilities,fitted.predict_proba(scale.transform(valid_x))[:,1],atol=1e-6):
                    raise ValueError('Exported linear model changed probabilities')
                summary=grouped(vy,probabilities,vm);key=selection_key(summary)
                models.append(model);grid.append(dict(feature=kind,equalize=equalize,C=c,selection_key=key,validation=summary))
                print(f'{kind} equalize={equalize} C={c}: validation domain-mean BA={key[0]:.4f}',flush=True)
        chosen=max(range(len(grid)),key=lambda i:tuple(grid[i]['selection_key']))
        pixel_candidates=[i for i in range(len(grid)) if grid[i]['feature']=='pixels']
        pixel=max(pixel_candidates,key=lambda i:tuple(grid[i]['selection_key']))
        hog_candidates=[i for i in range(len(grid)) if grid[i]['feature']=='hog']
        hog_reference=max(hog_candidates,key=lambda i:tuple(grid[i]['selection_key']))
        model_paths={}
        for name,index in [('selected',chosen),('pixel_reference',pixel),('hog_reference',hog_reference)]:
            path=model_folder/(name+'.json');dump(path,models[index]);model_paths[name]=dict(file=path.name,sha256=sha(path),configuration={k:models[index][k] for k in ['feature','equalize','C']})
        cnn=IntelEye(work/'open_closed_eye.onnx')
        reference=grouped(vy,cnn.probabilities(vx),vm)
        dump(result/'calibration_candidates.json',grid)
        dump(result/'calibration_reference_cnn.json',{'note':'MRL pretraining overlap: calibration reference, not eligible for clean MRL holdout','validation':reference})
        frozen=dict(models=model_paths,selection_index=chosen,validation_selection=grid[chosen],
                    protocol_sha256=source_sha(protocol),code_sha256={f.relative_to(ROOT).as_posix():source_sha(f) for f in code},
                    calibration_cache_sha256={str(f.name):sha(f) for f in [cache/'train.npz',cache/'train_metadata.json',cache/'validation.npz',cache/'validation_metadata.json']},
                    intel_model_sha256=sha(work/'open_closed_eye.onnx'),mrl_archive_sha256=sha(work/'mrl-complete.zip'),
                    test_subjects_unread=True,weights_publication='local only; data redistribution terms not assumed MIT')
        dump(frozen_path,frozen)
        print(json.dumps({'selected':model_paths['selected'],'validation':grid[chosen]['validation']['pooled']},indent=2))
        return
    if (result/'test_summary.json').exists():raise ValueError('Test already evaluated; keep frozen results')
    frozen=json.loads(frozen_path.read_text())
    if source_sha(protocol)!=frozen['protocol_sha256']:raise ValueError('Protocol changed after freeze')
    for name,checksum in frozen['code_sha256'].items():
        if source_sha(ROOT/name)!=checksum:raise ValueError(f'Changed frozen source {name}')
    x,y,meta=load(cache,'test');summaries={}
    for name,entry in frozen['models'].items():
        path=model_folder/entry['file']
        if sha(path)!=entry['sha256']:raise ValueError('Trained model differs from frozen hash')
        model=json.loads(path.read_text());probabilities=appearance_probability(x,model)
        summaries[name]=grouped(y,probabilities,meta)
        np.save(work/(name+'_test_probabilities.npy'),probabilities)
    if sha(work/'open_closed_eye.onnx')!=frozen['intel_model_sha256']:raise ValueError('Reference model changed')
    rgb=np.array([m['dataset']=='RTBENE' for m in meta])
    reference=IntelEye(work/'open_closed_eye.onnx').probabilities(x[rgb])
    summaries['intel_reference']={'MRL':'not evaluated: pretraining overlap',
                                  'RTBENE':metrics(y[rgb],reference),
                                  'groups':grouped(y[rgb],reference,[m for m in meta if m['dataset']=='RTBENE'])['groups']}
    dump(result/'test_summary.json',summaries)
    dump(result/'test_cache_hashes.json',{f.name:sha(f) for f in [cache/'test.npz',cache/'test_metadata.json']})
    print(json.dumps({name:value.get('pooled',value) for name,value in summaries.items()},indent=2))


if __name__=='__main__':main()
