import numpy as np
def public_groups(a):
 # Public regex features 0..25 only. No gold graph or hidden IDs.
 x=a[:,:26]>0
 return np.select([x[:,13],x[:,10]&x[:,15],x[:,2]|x[:,1],x[:,0]|x[:,3],x[:,14],x[:,9],x[:,16],x[:,12]],range(8),8)
