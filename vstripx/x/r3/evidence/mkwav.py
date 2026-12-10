import sys, numpy as np
from scipy.io import wavfile
y=np.fromfile(sys.argv[1]); wavfile.write(sys.argv[2], int(sys.argv[3]), y.astype(np.float32))
