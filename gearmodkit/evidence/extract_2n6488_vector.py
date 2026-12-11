#!/usr/bin/env python3
"""Extract 2N6488 (NPN, TJ=25C) hFE (Fig.8) and VBE@VCE=2V (Fig.10) from the vector paths of onsemi 2N6487/D.
No visual reading: axis calibration from gridline coordinates, curve = bezier paths in the PDF.
usage: extract_2n6488.py 2n6487-d.pdf > 2N6488_vbe_hfe.csv"""
import sys, math, pymupdf
d = pymupdf.open(sys.argv[1])
def bez(it, n=200):
    pts = []
    for s in it:
        if s[0] == 'c':
            P = [(q.x, q.y) for q in s[1:5]]
            for k in range(n + 1):
                t = k / n; u = 1 - t
                pts.append((u**3*P[0][0]+3*u*u*t*P[1][0]+3*u*t*t*P[2][0]+t**3*P[3][0],
                            u**3*P[0][1]+3*u*u*t*P[1][1]+3*u*t*t*P[2][1]+t**3*P[3][1]))
        elif s[0] == 'l': pts += [(s[1].x, s[1].y), (s[2].x, s[2].y)]
    return pts
def at(pts, x): return min(pts, key=lambda q: abs(q[0]-x))[1]
# Fig.8 (page 4, left plot): x log 0.2A@93 .. 20A@299 ; y log 100@563, 10@635 (gridlines)
p8 = d[3].get_drawings()[272]['items']
# Fig.10 (page 5, left plot): x log 0.2A@89.5 .. 20A@294.9 ; y linear 0V@412.6, 2.8V@268.5
p10 = d[4].get_drawings()[180]['items']
h8, h10 = bez(p8), bez(p10)
print("# src=onsemi_2n6488_2n6487d page=Fig.8/10 method=vector")
print("# 2N6488 typical TJ=25C VCE=2.0V. Extracted from PDF vector paths of onsemi 2N6487/D Rev.16 (Fig.8 hFE page 4 drawing 272; Fig.10 VBE@VCE=2V page 5 drawing 180) by tools/extract_2n6488.py; axis calibrated on gridlines.")
print("vbe_v,vce_v,ic_a,ib_a")
for I in (0.2, 0.3, 0.5, 0.7, 1, 1.5, 2, 3, 4, 5, 7, 10):
    hfe = 100 * 10**((563 - at(h8, 93 + 103*math.log10(I/0.2))) / 72.0)
    vbe = (412.6 - at(h10, 89.5 + 102.7*math.log10(I/0.2))) / 51.5
    print(f"{vbe:.3f},2.0,{I},{I/hfe:.6f}")
