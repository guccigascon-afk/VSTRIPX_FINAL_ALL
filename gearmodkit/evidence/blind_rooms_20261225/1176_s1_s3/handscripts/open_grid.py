# open_grid.py src dst k : drop strokes thinner than k px (grid), keep the curves (recipe of kit/TOOLS.md, no rotation)
import sys
from PIL import Image, ImageFilter
s,d,k=sys.argv[1:]; k=int(k)
im=Image.open(s).convert('L').point(lambda p:0 if p<128 else 255)
im.filter(ImageFilter.MaxFilter(k)).filter(ImageFilter.MinFilter(k)).save(d)
