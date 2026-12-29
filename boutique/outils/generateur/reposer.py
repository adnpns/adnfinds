"""reposer.py toile.png detoure.png genere.png sortie.png  Remet le VRAI vêtement, pixel pour pixel, dans un décor généré.
toile : la vraie photo sur toile 4:5 (celle donnée au générateur). detoure : le vêtement détouré (RGBA). L'image générée ne fournit que le décor, l'ombre portée et la lumière."""
import sys,cv2,numpy as np
T,D,G=[cv2.imread(x,cv2.IMREAD_UNCHANGED) for x in sys.argv[1:4]];T=T[...,:3];G=G[...,:3]
sort=(1600,2000);k=sort[0]/T.shape[1]
# 1. où est le détourage dans la toile (échelle + position)
def place(D,T):
    b=None;f0=.25;t=cv2.resize(T,None,fx=f0,fy=f0,interpolation=cv2.INTER_AREA)
    for e in np.arange(.7,1.31,.01):
        d=cv2.resize(D,None,fx=f0*e,fy=f0*e,interpolation=cv2.INTER_AREA)
        if d.shape[0]>t.shape[0] or d.shape[1]>t.shape[1]: continue
        r=cv2.matchTemplate(t,d[...,:3],cv2.TM_CCORR_NORMED,mask=(d[...,3]>200).astype(np.uint8));_,v,_,p=cv2.minMaxLoc(r)
        if b is None or v>b[0]: b=(v,e,p[0]/f0,p[1]/f0)
    return b
v,e,x,y=place(D,T);print('repérage',round(v,4),'échelle',round(e,2))
M=np.float32([[k*e,0,k*x],[0,k*e,k*y]]);a=cv2.warpAffine(D[...,3],M,sort,flags=cv2.INTER_AREA);
R=cv2.resize(T,sort,interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_LANCZOS4);G=cv2.resize(G,sort,interpolation=cv2.INTER_LANCZOS4)
g=lambda i:cv2.GaussianBlur(cv2.cvtColor(i,cv2.COLOR_BGR2GRAY),(0,0),3)
# 2. recaler le décor sur le vêtement si le générateur a un peu bougé
q=lambda i:cv2.resize(i,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA);zone=cv2.dilate((a>128).astype(np.uint8)*255,np.ones((25,25),np.uint8))
W=np.eye(2,3,dtype=np.float32);cc=0
for f in (.25,.5):  # du grossier au fin, sur les contours : la lumière change, pas les coutures
    z=lambda i:cv2.resize(i,None,fx=f,fy=f,interpolation=cv2.INTER_AREA);c=lambda i:cv2.GaussianBlur(cv2.morphologyEx(z(i),cv2.MORPH_GRADIENT,np.ones((3,3),np.uint8)),(0,0),2)
    V=W.copy();V[:,2]*=f
    try:
        cc,V=cv2.findTransformECC(c(g(R)),c(g(G)),V,cv2.MOTION_AFFINE,(3,80,1e-5),z(zone),3);V[:,2]/=f
        if np.abs(V-W)[:,2].max()<60: W=V
    except cv2.error: print('décor laissé tel quel')
print('accord décor',round(cc,3),'déplacement',W.round(3).tolist());G=cv2.warpAffine(G,W,sort,flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
# 3. lumière du décor transférée au vrai tissu (basses fréquences seulement)
a=cv2.GaussianBlur(cv2.erode(a,np.ones((3,3),np.uint8)),(0,0),1).astype(np.float32)/255;SG=18;m=(a>.9).astype(np.float32);n=cv2.GaussianBlur(m,(0,0),SG)+1e-3
bf=lambda i:np.dstack([cv2.GaussianBlur(i[...,c]*m,(0,0),SG) for c in range(3)])/n[...,None]
Rf,Gf=R.astype(np.float32),G.astype(np.float32);lr,lg=bf(Rf).mean(2),bf(Gf).mean(2);rat=np.clip(lg/np.maximum(lr,4),.5,1.7)
tint=bf(Gf)/np.maximum(lg,4)[...,None]/(bf(Rf)/np.maximum(lr,4)[...,None]);tint=np.clip(tint,.94,1.06)
V=np.nan_to_num(Rf*rat[...,None]*np.nan_to_num(tint,nan=1.))
# grain accordé à celui du décor
fond=(a<.01);h=Gf.mean(2)-cv2.GaussianBlur(Gf.mean(2),(0,0),1.5);s=min(np.median(np.abs(h[fond]))*1.48,5);gr=cv2.GaussianBlur(np.random.default_rng(1).normal(0,1,V.shape[:2]).astype(np.float32),(0,0),.9);V+=(gr/gr.std()*s*.6)[...,None]
O=Gf*(1-a[...,None])+V*a[...,None];cv2.imwrite(sys.argv[4],O.clip(0,255).astype(np.uint8))
