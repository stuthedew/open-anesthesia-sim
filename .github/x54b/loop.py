import sys,time,os
sys.path[:0]=['.github/x54b', '.']

from PySide6.QtWidgets import QApplication
app=QApplication([])
import x54b_probe as P
t=time.time()
while time.time()-t<120: P.check('loop')
print(P.seen)
