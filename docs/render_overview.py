"""Render the documentation overview as SVG and PNG. Requires Pillow only."""

from pathlib import Path
import html
import math
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
W, H = 1600, 1200
BG, FG, MUTED = '#f6f8fc', '#16243a', '#526277'
TEAL, AMBER, PURPLE = '#087f82', '#9a6300', '#6850a1'
image = Image.new('RGB', (W, H), BG)
draw = ImageDraw.Draw(image)
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">',
       '<title id="title">Guardian Agent system and evidence overview</title>',
       '<desc id="desc">Measured recorded inputs run through QNX perception and feed host replay. Synthetic trip history supplies the host profile. A separate synthetic fixture demonstrates the host intervention policy. RGB tracking remains a failed host calibration experiment.</desc>',
       f'<rect width="{W}" height="{H}" fill="{BG}"/>']


def font(size, bold=False):
    names = (['C:/Windows/Fonts/segoeuib.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'] if bold else
             ['C:/Windows/Fonts/segoeui.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'])
    for name in names:
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    raise RuntimeError('Install Segoe UI or DejaVu Sans to render this figure')


def text(x, y, value, size=22, color=FG, bold=False, width=1504):
    f = font(size, bold)
    if draw.textlength(value, font=f) > width:
        raise ValueError('Text exceeds its column: ' + value)
    draw.text((x, y), value, font=f, fill=color, anchor='lt')
    svg.append(f'<text x="{x}" y="{y}" dominant-baseline="text-before-edge" font-family="Segoe UI, Arial, sans-serif" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}">{html.escape(value)}</text>')


def rect(x, y, w, h, fill='white', stroke='#d5deea', radius=18):
    draw.rounded_rectangle((x, y, x+w, y+h), radius=radius, fill=fill, outline=stroke, width=2)
    svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')


def arrow(points, color, dashed=False):
    if dashed:
        for (x1,y1),(x2,y2) in zip(points, points[1:]):
            length=math.hypot(x2-x1,y2-y1)
            for start in range(0, int(length), 17):
                a=start/length; b=min(start+10,length)/length
                draw.line((x1+(x2-x1)*a,y1+(y2-y1)*a,x1+(x2-x1)*b,y1+(y2-y1)*b),fill=color,width=3)
    else:
        draw.line(points,fill=color,width=3)
    x,y=points[-1]; px,py=points[-2]; angle=math.atan2(y-py,x-px)
    tip=[(x,y),(x-13*math.cos(angle)+6*math.sin(angle),y-13*math.sin(angle)-6*math.cos(angle)),
         (x-13*math.cos(angle)-6*math.sin(angle),y-13*math.sin(angle)+6*math.cos(angle))]
    draw.polygon(tip,fill=color)
    dash=' stroke-dasharray="10 7"' if dashed else ''
    svg.append(f'<polyline points="{" ".join(f"{a},{b}" for a,b in points)}" fill="none" stroke="{color}" stroke-width="3"{dash}/>')
    svg.append(f'<polygon points="{" ".join(f"{a:.2f},{b:.2f}" for a,b in tip)}" fill="{color}"/>')


text(48, 34, 'GUARDIAN AGENT', 36, bold=True)
text(48, 86, 'Offline QNX perception + personalized host policy', 28)
text(48, 130, 'Solid teal = measured telemetry     Dashed amber = synthetic inputs     Purple = host policy flow', 22, MUTED)

# Execution boundaries and measured integration.
rect(48, 205, 670, 405, '#edf9f8', TEAL)
text(76, 228, 'QNX GUEST  |  C++ / ncnn', 25, TEAL, True, 614)
text(76, 270, 'QNX 8.0 x86_64 in QEMU TCG', 23, width=614)
rect(76, 320, 614, 85, stroke=TEAL)
text(98, 335, 'MEASURED INPUT', 18, TEAL, True, 570)
text(98, 365, '52 recorded public-video frames at 5 fps', 23, width=570)
arrow([(383,405),(383,435)], TEAL)
rect(76,435,614,92,stroke=TEAL)
text(98,448,'RFB-320 face detection → PFLD 98 landmarks',23,width=570)
text(98,483,'EAR + face-box motion → JSONL',23,width=570)
text(76,551,'Sampled blink counts remain experimental.',21,MUTED,width=614)
text(76,579,'TCG / scalar timing does not establish online speed.',20,MUTED,width=614)

text(870, 221, 'HOST  |  Python', 25, PURPLE, True, 650)
rect(870,290,648,120,'#edf9f8',TEAL)
text(894,307,'MEASURED JSONL REPLAY',20,TEAL,True,600)
text(894,341,'EAR trend + quality / unknown presentation',23,width=600)
text(894,377,'Measured open-eye EAR seeds the profile baseline.',20,MUTED,width=600)
arrow([(718,481),(788,481),(788,350),(870,350)],TEAL)
text(735,491,'JSONL',18,TEAL,width=110)

# Synthetic sources are visibly separate from QNX inference.
rect(48,660,670,230,'#fff7e7',AMBER)
text(76,682,'SYNTHETIC INPUTS',25,AMBER,True,614)
text(76,731,'14 days / 28 trips / fixed seed 487',23,width=614)
text(76,767,'Trip context + injected fatigue-onset patterns',21,width=614)
text(76,817,'Separate 60-second scripted policy fixture',23,width=614)
text(76,853,'Scripted eye states, trip context and driver reply',21,width=614)

rect(870,480,648,150,'#f3effa',PURPLE)
text(894,498,'PERSONAL PROFILE',20,PURPLE,True,600)
text(894,535,'Learn context effects from synthetic trip history',23,width=600)
text(894,573,'Measured EAR seed + synthetic personal baselines',21,width=600)
text(894,603,'Profile files stay on the host.',18,MUTED,width=600)
arrow([(1194,410),(1194,480)],TEAL)
arrow([(718,751),(817,751),(817,553),(870,553)],AMBER,True)

rect(870,690,648,200,'#f3effa',PURPLE)
text(894,708,'EXPLICIT RISK & INTERVENTION POLICY',20,PURPLE,True,600)
text(894,748,'Measured replay OR a labeled synthetic fixture',23,width=600)
text(894,790,'Voice → rest-stop lookup → cooling',23,width=600)
text(894,828,'Tools are simulated; reports use fixed templates.',21,width=600)
text(894,860,'No LLM. Replay reopening does not prove efficacy.',19,MUTED,width=600)
arrow([(1194,630),(1194,690)],PURPLE)
arrow([(718,835),(870,835)],AMBER,True)
arrow([(1518,350),(1552,350),(1552,747),(1518,747)],TEAL)

rect(48,950,1470,138,'#eaf0f7','#7e91ab')
text(76,970,'HOST EXPERIMENTAL EVALUATION  |  separate from the QNX guest pipeline',23,bold=True,width=1414)
text(76,1011,'RGB eye crops, appearance classifiers and IoU tracking were evaluated on calibration clips.',22,width=1414)
text(76,1047,'Tracked CNN precision 22.75% < 50% stop gate. Optimization stopped; no new QNX deployment.',22,width=1414)
text(48,1120,'Scope limits',22,bold=True)
text(48,1154,'Real-world fatigue prediction and hardware performance remain unvalidated. The new RGB holdout remains unused.',22,MUTED)

svg.append('</svg>')
(OUT/'project-overview.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8')
image.save(OUT/'project-overview.png',optimize=True)
print(f'Rendered {W}x{H} overview SVG and PNG')
