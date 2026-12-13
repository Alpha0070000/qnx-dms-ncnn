"""Check eye-label polarity, input preprocessing and subject blinding."""

import io
import json
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'agent'))
from eye_appearance import IntelEye,features,resized_bgr
from evaluate_appearance import metrics
from prepare_appearance import mrl_examples,rtbene_examples


def png():
    image=np.full((24,40,3),128,np.uint8)
    ok,data=cv2.imencode('.png',image)
    assert ok
    return data.tobytes()


class AppearanceTests(unittest.TestCase):
    def test_mrl_label_polarity_and_heldout_not_decoded(self):
        with tempfile.TemporaryDirectory() as temp:
            archive=Path(temp)/'mrl.zip'
            with zipfile.ZipFile(archive,'w') as out:
                out.writestr('mrl/s0001/s0001_00001_0_1_0_0_1_01.png',png())
                out.writestr('mrl/s0001/s0001_00002_0_1_1_0_1_01.png',png())
                out.writestr('mrl/s0021/s0021_00001_0_0_0_0_0_01.png',b'Invalid pixels must never be decoded')
            rows=mrl_examples(archive,[1])
            self.assertEqual(sorted(y for _,y,_ in rows),[0,1])
            self.assertTrue(all(m['subject']==1 and m['glasses']==1 for _,_,m in rows))
            self.assertTrue(all(image.shape==(32,32,3) for image,_,_ in rows))

    def test_rtbene_uses_left_eye_and_discards_uncertain(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            (folder/'s000_blink_labels.csv').write_text('left_1.png,0.0\nleft_2.png,1.0\nleft_3.png,0.5\nright_1.png,1.0\n')
            with tarfile.open(folder/'s000_noglasses_eyes.tar','w') as archive:
                for name in ['left_1.png','left_2.png']:
                    data=png();info=tarfile.TarInfo('s000_noglasses/natural/left/'+name);info.size=len(data)
                    archive.addfile(info,io.BytesIO(data))
            rows=rtbene_examples(folder,[0])
            self.assertEqual(len(rows),2)
            self.assertEqual(sorted(y for _,y,_ in rows),[0,1])

    def test_feature_dimensions_and_finite_values(self):
        image=np.random.default_rng(487).integers(0,256,(24,40,3),dtype=np.uint8)
        self.assertEqual(features([image],'pixels',False).shape,(1,1024))
        result=features([image],'hog',True)
        self.assertEqual(result.shape,(1,324))
        self.assertTrue(np.isfinite(result).all())

    def test_intel_preprocessing_and_class_order(self):
        class Session:
            def run(self,outputs,inputs):
                x=inputs['input.1']
                np.testing.assert_allclose(x[0,:,0,0],(np.array([0,127,255])-127)/255,atol=1e-7)
                return [np.array([[[[.2]],[[.8]]]],np.float32)]
        model=IntelEye.__new__(IntelEye);model.session=Session();model.input='input.1'
        image=np.zeros((32,32,3),np.uint8);image[:]=[0,127,255]
        self.assertAlmostEqual(model.probabilities([image])[0],.8,places=6)

    def test_invalid_image_rejected(self):
        with self.assertRaises(ValueError):resized_bgr(None)

    def test_already_normalized_tensor_is_rejected(self):
        with self.assertRaises(ValueError):resized_bgr(np.zeros((32,32,3),np.float32))

    def test_metrics_use_closed_as_positive(self):
        result=metrics(np.array([0,0,1,1]),np.array([.1,.8,.9,.2]))
        self.assertEqual((result['tp'],result['fp'],result['fn'],result['tn']),(1,1,1,1))
        self.assertEqual(result['balanced_accuracy'],.5)

    def test_protocol_subject_sets_are_disjoint(self):
        p=json.loads(Path(__file__).with_name('appearance_protocol.json').read_text())
        for name in ['MRL','RTBENE']:
            train=set(p['calibration'][name]['train_subjects']);val=set(p['calibration'][name]['validation_subjects'])
            test=set(p['holdout'][name]['subjects'])
            self.assertFalse(train&val or train&test or val&test)


if __name__=='__main__':unittest.main()
