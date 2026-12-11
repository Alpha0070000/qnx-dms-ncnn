"""Plot retained held-out results without refitting or reading source labels."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results-dir',type=Path,default=Path(__file__).with_name('results')/'calibrated')
    args = parser.parse_args()
    r = args.results_dir
    data = json.loads((r/'test_summary.json').read_text())
    ratio = json.loads((r/'ear_parameters.json').read_text())['ratio']
    fig,axs = plt.subplots(2,1,figsize=(12,7.8),layout='constrained')
    for shift,label,key in [(-.25,'Raw 0.291','legacy_0.291'),(0,'Fitted absolute + filter','fitted_absolute'),(.25,'Relative + filter','relative')]:
        a=data[key]['aggregate'];tp,fp,fn=a['event_tp'],a['event_fp'],a['event_fn']
        vals=[100*tp/(tp+fp) if tp+fp else 0,100*tp/(tp+fn) if tp+fn else 0,200*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0]
        bars=axs[0].bar([i+shift for i in range(3)],vals,width=.25,label=label)
        axs[0].bar_label(bars,fmt='%.1f%%',padding=3)
    axs[0].set(xticks=range(3),xticklabels=['Precision','Recall','F1'],ylim=(0,110),ylabel='Blink events (%)',title='Held-out videos 4 + 8; common prefix excluded; IoU >= 0.1')
    axs[0].legend()
    for video in ['4','8']:
        rows=[json.loads(l) for l in (r/f'video{video}_calibrated.jsonl').read_text().splitlines()]
        ready=[v for v in rows if v['ear_threshold'] and v['ear_filtered'] is not None]
        axs[1].plot([v['timestamp_s'] for v in ready],[v['ear_filtered']/v['ear_baseline'] for v in ready],label=f'Video {video}',alpha=.7,linewidth=.7)
    axs[1].axhline(ratio,color='red',linestyle='--',label=f'Frozen ratio {ratio:.3f}')
    axs[1].set(xlabel='Capture time (s)',ylabel='Filtered EAR / prefix baseline',title='Derived model signals; not fatigue ground truth')
    axs[1].legend(ncol=3)
    fig.savefig(r/'calibration-holdout.png',dpi=150)


if __name__ == '__main__':
    main()
