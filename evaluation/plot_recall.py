"""Plot retained new-holdout blink counts; no labels are read or parameters fitted."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results-dir',type=Path,default=Path(__file__).with_name('results')/'recall')
    args=p.parse_args();r=args.results_dir
    data=json.loads((r/'test_summary.json').read_text())
    fig,axs=plt.subplots(2,1,figsize=(12,8),layout='constrained')
    policies=[('Raw .291','raw_0.291'),('Prior absolute','previous_absolute'),('Prior relative','previous_relative'),('Temporal blink','selected')]
    for j,(label,key) in enumerate(policies):
        a=data[key]['aggregate'];t,f,n=a['event_tp'],a['event_fp'],a['event_fn']
        values=[100*t/(t+f) if t+f else 0,100*t/(t+n) if t+n else 0,200*t/(2*t+f+n) if 2*t+f+n else 0]
        bars=axs[0].bar([i+(j-1.5)*.2 for i in range(3)],values,width=.2,label=label)
        axs[0].bar_label(bars,fmt='%.1f',padding=3,fontsize=9)
    axs[0].set(xticks=range(3),xticklabels=['Precision','Recall','F1'],ylim=(0,115),ylabel='Blink events (%)',title='New holdout 9 / 10 / 11; same truth, prefix and IoU >= 0.1')
    axs[0].legend(ncol=2)
    for i,(video,result) in enumerate(data['selected']['videos'].items()):
        e=result['blink_events'];t,f,n=e['tp'],e['fp'],e['fn']
        axs[1].bar(i-.18,t,width=.32,color='#32a477',label='TP' if i==0 else None)
        axs[1].bar(i-.18,f,bottom=t,width=.32,color='#db7556',label='FP' if i==0 else None)
        axs[1].bar(i+.18,t,width=.32,color='#32a477')
        axs[1].bar(i+.18,n,bottom=t,width=.32,color='#9da7b1',label='FN' if i==0 else None)
        axs[1].text(i-.18,t+f+.4,str(t+f),ha='center')
        axs[1].text(i+.18,t+n+.4,str(t+n),ha='center')
    axs[1].set(xticks=range(3),xticklabels=['Video '+v for v in data['selected']['videos']],ylabel='Events',title='Temporal policy: predicted (left = TP+FP), annotated (right = TP+FN)')
    axs[1].margins(y=.2);axs[1].legend()
    fig.savefig(r/'recall-holdout.png',dpi=150)


if __name__=='__main__':main()
