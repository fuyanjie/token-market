"""Fixed-service adaptations. Only training labels or chosen training feedback enter fit.
No access to any evaluation arrays, labels or IDs in this module.
"""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logsumexp
from scipy.linalg import solve

DIRECT = tuple('D'+str(i) for i in range(1,10))
PROTOCOLS = ('D8','V88','G88','J888')
IMPLICIT = ('D8','P8','H8')
EXPLICIT = ('Y88','G88','F888','J888')
STD = 'Select-Then-Decompose'


def fit_scale(x):
    sd = np.maximum(x.std(0), .10)
    return np.stack([x.mean(0),sd])


def features(x, scale):
    return np.column_stack([np.ones(len(x)), np.clip((x-scale[0])/scale[1], -5,5)])


def ridge(x,y,reg=100.):
    a = x.T@x
    a.flat[::len(a)+1] += reg
    a[0,0] -= reg
    return solve(a,x.T@y,assume_a='pos')


def logistic(x, y, penalty, categorical=False):
    """Small multi-output logit, or a single multinomial with a shared denominator."""
    def fun(w):
        b=w.reshape(x.shape[1],y.shape[1])
        scores=x@b
        if categorical:
            logp=scores-logsumexp(scores,axis=1,keepdims=True)
            err=np.exp(logp)-y
            loss=-np.sum(y*logp)
        else:
            err=expit(scores)-y
            loss=np.sum(np.logaddexp(0.,scores)-y*scores)
        grad=x.T@err
        grad[1:] += penalty*b[1:]
        return loss+.5*penalty*np.sum(b[1:]**2),grad.ravel()
    ans=minimize(fun,np.zeros(x.shape[1]*y.shape[1]),jac=True,method='L-BFGS-B',
                 options=dict(maxiter=2200,ftol=1e-8,maxcor=26))
    if not ans.success or not np.isfinite(ans.fun):
        raise ArithmeticError(str(ans.message))
    return ans.x.reshape(x.shape[1],y.shape[1])


def public_actions(menu,book,limits):
    """Same-model paths. Encode identity, public workflow type, steps and caps."""
    arms=[a for a in menu if len({s[-1] for s in book[a]})==1]
    kinds=sorted(set(a[0] for a in arms))
    f=[]
    for a in arms:
        path=book[a]
        f.append([int(a[-1]==d[-1]) for d in DIRECT]+[int(a[0]==k) for k in kinds]+
                 [len(path)/3.,sum(limits[s] for s in path)/352.])
    return arms,np.array(f,float)


def surge(q):
    """Project three expected success rates onto a shifted-surge utility profile."""
    t=np.array([96,224,352],float)/352
    tau,beta=np.meshgrid([0,.10,.20,.25,.30,.4,.5,.62,.8],[.05,.25,.5,1.,1.5,2.,3.,4.,6.,8.])
    dx=np.maximum(t[None,:]-tau.reshape(-1,1),0)
    h=dx*np.exp(-beta.reshape(-1,1)*dx)
    h/=np.linalg.norm(h,axis=1,keepdims=True)
    # Nonnegative least squares in each direction, then compare squared residuals.
    chosen=h[np.argmax(q@h.T,axis=1)]
    return np.clip((chosen*q).sum(1,keepdims=True)*chosen,0,1)


def shadow(u,c,target):
    """Training mix only. The outside option has utility and charge zero."""
    def spending(lam):
        v=u-lam*c/1000
        j=np.argmax(v,axis=1)
        return np.where(v.max(1)>0, c[np.arange(len(j)),j], 0.).mean()
    if spending(0)<=target:
        return 0.
    lo=0.
    hi=1.
    while spending(hi)>target and hi<1e6:
        hi*=2
    for _ in range(40):
        mid=(lo+hi)/2
        if spending(mid)>target:
            lo=mid
        else:
            hi=mid
    return hi


def online_context(x):
    """Use a low-dimensional projection of the 30 counts, format slots and public extras.
    Excludes hashed text. Unit norm keeps the confidence coefficient interpretable.
    """
    f=np.column_stack([x[:,1:44],x[:,268:]])
    f/=np.maximum(1.,np.linalg.norm(f,axis=1,keepdims=True))
    return np.column_stack([np.ones(len(x)),f])


def uni_values(x,attrs,inv,theta,alpha):
    k=len(x)
    # LinUCB on [x, action]. Factor the quadratic form without building all outer products.
    score=x@theta[:k]+attrs@theta[k:]
    v=x@inv[:k,:k]@x+2.*attrs@(inv[k:,:k]@x)
    v+=np.einsum('ij,ij->i',attrs@inv[k:,k:],attrs)
    return score+alpha*np.sqrt(np.maximum(0.,v))


def adjust(inv,theta,x,reward):
    """One Sherman–Morrison rank-one update for a chosen action only."""
    a=inv@x
    k=a/(1.+a@x)
    theta += k*(reward-x@theta)
    inv -= np.outer(k,a)


def pilot_values(x,inv,theta,alpha):
    b=np.einsum('aij,j->ai',inv,x)
    return theta@x+alpha*np.sqrt(np.maximum(0.,b@x))


def bandit_fit(method,alpha,x,feedback,rng,attrs=None):
    x=online_context(x)
    if method=='UniScale':
        dim=x.shape[1]+attrs.shape[1]
        inv=np.eye(dim)
        theta=np.zeros(dim)
        for i in rng.permutation(len(x)):
            a=np.argmax(uni_values(x[i],attrs,inv,theta,alpha))
            y,fee=feedback.observe(i,a)
            reward=.9*y+.1*(1.-np.log1p(fee)/np.log(1001.))
            adjust(inv,theta,np.r_[x[i],attrs[a]],reward)
        return dict(inv=inv,theta=theta,attrs=attrs)
    # PILOT. The cold prior and streamed observations have disjoint materials.
    prior,y,holds=feedback.prior()
    b=ridge(x[prior],y,reg=20.)
    caphead=ridge(x[prior],holds,reg=20.)
    strength=1./np.maximum(.05,y.mean(0))
    inv=np.eye(x.shape[1])[None,:,:]/strength[:,None,None]
    theta=b.T.copy()
    for i in rng.permutation(np.flatnonzero(~prior)):
        a=np.argmax(pilot_values(x[i],inv,theta,alpha))
        y,_=feedback.observe(i,a)
        adjust(inv[a],theta[a],x[i],y)
    return dict(inv=inv,theta=theta,caphead=caphead)


def fit(method,param,seed,train,menu,book,limits):
    """train is a fit-only view. Methods with streaming feedback never receive a reward matrix."""
    scale=fit_scale(train.x)
    x=features(train.x,scale)
    rng=np.random.default_rng(seed)
    model=dict(scale=scale,param=np.array(param),method=np.array(method))
    if method in ('PILOT','UniScale'):
        if method=='PILOT':
            arms,attrs=DIRECT,None
        else:
            arms,attrs=public_actions(menu,book,limits)
        feedback=train.feedback(arms,seed,method)
        model.update(bandit_fit(method,param,x,feedback,rng,attrs))
        audit=feedback.audit()
    else:
        arms={'BEST-Route':DIRECT+('K88',),'CLEAR':IMPLICIT,'CAP':PROTOCOLS,
              STD:IMPLICIT+EXPLICIT}[method]
        y,cost,hold,audit=train.outcomes(arms)
        if method=='CAP':
            order=np.argsort(cost.mean(0),kind='stable')
            first=(y[:,order]>0).argmax(axis=1)
            label=np.where(y.any(axis=1),order[first],len(arms))
            model['router']=logistic(x,np.eye(5)[label],1./param,True)
            model['order']=order
        else:
            model['bill']=ridge(x,np.c_[cost,hold])
            if method=='BEST-Route':
                # D9 is always an eligible reference, so no D9-vs-D9 head is fitted.
                idx=[j for j,a in enumerate(arms) if a!='D9']
                label=(y[:,idx]>=y[:,[arms.index('D9')]]).astype(float)
                model['match']=logistic(x,label,20.)
            else:
                q=ridge(x,y)
                model['quality']=q
                if method=='CLEAR':
                    u=surge(np.clip(x@q,0,1))
                    c=np.clip((x@model['bill'])[:,:len(arms)],.01,1000.)
                    target=param*c[:,0].mean()
                    model.update(price=np.array(shadow(u,c,target)),target=np.array(target))
                elif method==STD:
                    post,valid,a=train.validation_data(IMPLICIT+('D9',))
                    # The accounting log counts unique training cells, not feature reads.
                    audit.update(a)
                    v=fit_scale(post)
                    model.update(confscale=v,conf=logistic(features(post,v),valid[:,None],20.))
    model['arms']=np.array(arms)
    return model,audit


def upfront(model,x):
    """Row-separable, frozen decisions. No fitted statistic comes from other evaluation inputs."""
    method=str(model['method'])
    arms=model['arms']
    alpha=float(model['param'])
    z=features(x,model['scale'])
    if method=='CAP':
        return np.argmax(z@model['router'],axis=1)
    if method in ('PILOT','UniScale'):
        f=online_context(z)
        if method=='PILOT':
            hold=f@model['caphead']
            # Frozen deployment uses estimated reward, with actual holds decided at checkout.
            values=f@model['theta'].T
            return np.argmax(np.where(hold<=1000,values,-1.e8-hold),axis=1)
        return np.array([np.argmax(uni_values(r,model['attrs'],model['inv'],model['theta'],alpha)) for r in f])
    cost,hold=np.split(z@model['bill'],2,axis=1)
    cost=np.clip(cost,.01,1000.)
    if method=='BEST-Route':
        prob=expit(z@model['match'])
        ref=list(arms).index('D9')
        good=(np.insert(prob,ref,1.,axis=1)>=alpha)&(hold<=1000.)
        return np.where(good.any(axis=1),np.argmin(np.where(good,cost,np.inf),axis=1),ref)
    q=np.clip(z@model['quality'],0.,1.)
    if method=='CLEAR':
        value=surge(q)-float(model['price'])*cost/1000.
        value=np.where(hold<=1000.,value,-np.inf)
        return np.where(value.max(1)>0,np.argmax(value,axis=1),len(arms))
    return np.argmax(np.where(hold<=1000.,q-alpha*cost/1000.,-1.e8-hold),axis=1)


def validation_features(k,post,visible):
    return np.r_[post,np.log1p(visible),[float(k==a) for a in IMPLICIT+('D9',)]]


def actions(model,raw,rng):
    """Create view callbacks. A model may only examine purchased receipts in after/keep."""
    ids=upfront(model,raw)
    names=model['arms'].tolist()+[None]
    plans=[names[int(i)] for i in ids]
    if str(model['method'])!=STD:
        return plans,{}
    mu,sd=model['confscale']
    theta=model['conf'][:,0]
    def confidence(r):
        v=validation_features(r['role'],r['features'],r['visible'])
        return expit(theta[0]+np.clip((v-mu)/sd,-5,5)@theta[1:])
    def after(view):
        a=view['receipt']
        if confidence(a)>=.70:
            return None
        target=str(rng.choice(['P8','H8'])) if a['role']=='D8' else 'D9'
        return target if target in view['independent'] else None
    def keep(receipts):
        return confidence(receipts[0])>=confidence(receipts[-1])
    return plans,dict(after=after,keep=keep)
