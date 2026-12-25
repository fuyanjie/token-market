import numpy as np
def design(x,fit):
 t=x[fit,:30]
 return np.c_[np.clip((x[:,:30]-t.mean(0))/np.maximum(t.std(0),.25),-6,6),x[:,30:43]*2.5,x[:,43:]*4].astype(np.float32)
