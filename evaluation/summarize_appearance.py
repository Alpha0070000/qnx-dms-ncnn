"""Render aggregate frozen results; does not run inference or change parameters."""

import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
RESULT=ROOT/'evaluation/results/appearance'


def pct(value):return 'n/a' if value is None else f'{100*value:.2f}%'


def main():
    test=json.loads((RESULT/'test_summary.json').read_text(encoding='utf-8'))
    lines=['# Frozen eye-patch results', '',
           'Positive = closed. Image-level metrics on class-capped subject-disjoint samples; not blink-event metrics.', '',
           '| Dataset | Model | N | TP / FP / FN / TN | Precision | Recall | Balanced accuracy | F1 |',
           '|---|---|---:|---|---:|---:|---:|---:|']
    for domain in ['MRL','RTBENE']:
        for name in ['selected','hog_reference','intel_reference']:
            if name=='intel_reference':
                if domain=='MRL':continue
                m=test[name]['RTBENE']
            else:m=test[name]['groups'][domain]
            lines.append(f"| {domain} | {name} | {m['samples']} | {m['tp']} / {m['fp']} / {m['fn']} / {m['tn']} | {pct(m['precision'])} | {pct(m['recall'])} | {pct(m['balanced_accuracy'])} | {pct(m['f1'])} |")
    lines+=['', 'Intel MRL holdout is excluded because of MRL pretraining. Pixel reference equals selected; it is not a distinct improvement.', '',
            '| Official MRL subgroup | Model | Open / closed | Precision | Recall | Specificity | Balanced accuracy |',
            '|---|---|---:|---:|---:|---:|---:|']
    for group in ['MRL/glasses=0','MRL/glasses=1','MRL/light=0','MRL/light=1']:
        for name in ['selected','hog_reference']:
            m=test[name]['groups'][group]
            lines.append(f"| {group} | {name} | {m['samples']-m['closed_samples']} / {m['closed_samples']} | {pct(m['precision'])} | {pct(m['recall'])} | {pct(m['specificity'])} | {pct(m['balanced_accuracy'])} |")
    lines+=['', 'MRL light tags combine lighting conditions and image quality; they are not calibrated illuminance or daytime labels.', '',
            '| RT-BENE held-out subject | Selected BA / recall | HOG BA / recall | Intel BA / recall |',
            '|---|---:|---:|---:|']
    subjects=[k for k in test['selected']['groups'] if k.startswith('RTBENE/subject=')]
    for group in subjects:
        cells=[]
        for name in ['selected','hog_reference','intel_reference']:
            m=test[name]['groups'][group]
            cells.append(pct(m['balanced_accuracy'])+' / '+pct(m['recall']))
        lines.append('| '+group+' | '+' | '.join(cells)+' |')
    lines+=['', 'All configurations were selected on calibration subjects only. No test-time cutoff, feature, preprocessing or weight changes.', '']
    (RESULT/'TABLES.md').write_text('\n'.join(lines),encoding='utf-8',newline='\n')
    fig,axes=plt.subplots(1,2,figsize=(11,4.8),sharey=True)
    colors=['#2563a6','#de9131','#458b61']
    for ax,domain in zip(axes,['MRL','RTBENE']):
        names=['selected','hog_reference']+(['intel_reference'] if domain=='RTBENE' else [])
        values=[test[name]['RTBENE']['balanced_accuracy'] if name=='intel_reference' else test[name]['groups'][domain]['balanced_accuracy'] for name in names]
        bars=ax.bar(np.arange(len(names)),np.array(values)*100,color=colors[:len(names)],width=.58)
        ax.set_xticks(np.arange(len(names)),['Pixels (selected)' if n=='selected' else 'HOG' if n=='hog_reference' else 'Intel CNN' for n in names])
        ax.set_title(domain+(' (IR)' if domain=='MRL' else ' (RGB, no glasses)'))
        ax.axhline(50,color='gray',ls='--',lw=1)
        ax.set_ylim(0,105);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
        for bar,value in zip(bars,values):ax.text(bar.get_x()+bar.get_width()/2,bar.get_height()+1,f'{100*value:.1f}%',ha='center')
    axes[0].set_ylabel('Balanced accuracy (%)')
    fig.suptitle('New subject holdout: supplied eye patches, fixed decision cutoff 0.5')
    fig.text(.5,.01,'Not end-to-end blink detection. Intel/MRL omitted: pretraining overlap. Dashed line: constant-class BA.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.045,1,.94])
    fig.savefig(RESULT/'holdout.png',dpi=170)
    svg=RESULT/'holdout.svg'
    fig.savefig(svg)
    svg.write_text('\n'.join(line.rstrip() for line in svg.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8',newline='\n')
    plt.close(fig)
    print('Wrote TABLES.md, holdout.png, holdout.svg from frozen aggregate results')


if __name__=='__main__':main()
