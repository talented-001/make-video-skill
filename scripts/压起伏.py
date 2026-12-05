# 用 Praat（parselmouth，GPL-3）压小音调起伏、整体降音高。用法：压起伏.py 输入 输出 起伏倍数 降几个半音
import sys,numpy as np,parselmouth
from parselmouth.praat import call
src,dst,k,st=sys.argv[1],sys.argv[2],float(sys.argv[3]),float(sys.argv[4])
s=parselmouth.Sound(src);m=call(s,'To Manipulation',0.01,75,350);pt=call(m,'Extract pitch tier')
n=call(pt,'Get number of points');P=[(call(pt,'Get time from index',i),call(pt,'Get value at index',i)) for i in range(1,n+1)]
med=np.median([f for _,f in P]);new=call('Create PitchTier','p',s.xmin,s.xmax)
for t,f in P:call(new,'Add point',t,med*(f/med)**k*2**(st/12))
call([m,new],'Replace pitch tier');o=call(m,'Get resynthesis (overlap-add)');o.save(dst,'WAV')
