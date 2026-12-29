"""imprime.py photo.jpg genere.png sortie.png x,y,l,h [...]  Remet le vrai imprimé de la photo sur l'image générée (repérage de points communs, puis déformation)."""
import sys,cv2,numpy as np
ph=cv2.imread(sys.argv[1]);ge=cv2.imread(sys.argv[2]);H,W=ge.shape[:2];ge=cv2.resize(ge,None,fx=1.5,fy=1.5,interpolation=cv2.INTER_LANCZOS4)
sift=cv2.SIFT_create(6000,contrastThreshold=.01);G=cv2.cvtColor(ge,cv2.COLOR_BGR2GRAY);kg,dg=sift.detectAndCompute(G,None);out=ge.astype(np.float32)
for z in sys.argv[4:]:
    x,y,l,h=map(int,z.split(','));src=ph[y:y+h,x:x+l];g=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY)
    best=None
    for f in (1,.7,.5,.35):
        s=cv2.resize(g,None,fx=f,fy=f,interpolation=cv2.INTER_AREA);k,d=sift.detectAndCompute(s,None)
        if d is None or len(k)<8: continue
        m=[a for a,b in cv2.BFMatcher().knnMatch(d,dg,k=2) if a.distance<.82*b.distance]
        if len(m)<8: continue
        A=np.float32([k[i.queryIdx].pt for i in m])/f;B=np.float32([kg[i.trainIdx].pt for i in m]);M,ok=cv2.findHomography(A,B,cv2.USAC_MAGSAC,6)
        if M is not None and (best is None or ok.sum()>best[1]): best=(M,int(ok.sum()),A[ok[:,0]>0],B[ok[:,0]>0])
    if not best or best[1]<10: print(z,"pas de repères",best and best[1]);continue
    M=best[0];print(z,"points",best[1])
    # affinage par corrélation
    w=cv2.warpPerspective(g,M,(ge.shape[1],ge.shape[0]));mk=cv2.warpPerspective(np.full(g.shape,255,np.uint8),M,(ge.shape[1],ge.shape[0]))
    try:
        cc,T=cv2.findTransformECC(cv2.GaussianBlur(w,(0,0),2),cv2.GaussianBlur(G,(0,0),2),np.eye(2,3,dtype=np.float32),cv2.MOTION_AFFINE,(3,200,1e-6),mk,5);print(" ecc",round(cc,3))
        M=np.linalg.inv(np.vstack([T,[0,0,1]]))@M if cc>.5 else M
    except cv2.error: pass
    sz=(ge.shape[1],ge.shape[0]);ec=np.sqrt(abs(np.linalg.det(M[:2,:2])));lis=cv2.GaussianBlur(src,(0,0),max(.42/ec,.3)) if ec<1 else src;r=cv2.warpPerspective(lis,M,sz,flags=cv2.INTER_CUBIC).astype(np.float32)
    e=np.zeros(g.shape,np.float32);b=int(min(l,h)*.05)
    # seulement l'imprimé : ce qui s'écarte du tissu
    t=cv2.GaussianBlur(src,(0,0),min(l,h)*.012).astype(np.float32);f=np.median(t.reshape(-1,3),0);d=np.abs(t-f).max(2);d=cv2.dilate((d>30).astype(np.uint8),np.ones((int(min(l,h)*.02)|1,)*2,np.uint8))
    nb,lab,st,_=cv2.connectedComponentsWithStats(d);d=np.isin(lab,[i for i in range(1,nb) if st[i,4]>l*h*.004]).astype(np.uint8);pts=cv2.findNonZero(d);hu=np.zeros_like(d);cv2.fillConvexPoly(hu,cv2.convexHull(pts),1);d=cv2.dilate(hu,np.ones((int(min(l,h)*.02)|1,)*2,np.uint8));d=cv2.GaussianBlur(d.astype(np.float32),(0,0),min(l,h)*.012)
    e[b:-b,b:-b]=1;e=cv2.GaussianBlur(e,(0,0),b*.45)*d;a=cv2.warpPerspective(e,M,sz)[...,None]
    s=min(l,h)*.09*np.sqrt(abs(np.linalg.det(M[:2,:2])));n=lambda i:cv2.GaussianBlur(i,(0,0),s)
    ma=(a>.02).astype(np.float32);bas_r=np.dstack([n(r[...,i]*ma[...,0]) for i in range(3)])/np.maximum(n(ma[...,0]),.01)[...,None]
    # le tissu sous l'imprimé est prolongé depuis les bords (ombres comprises), l'imprimé s'y multiplie comme une encre
    k=6;pm=cv2.resize((a[...,0]>.01).astype(np.uint8),None,fx=1/k,fy=1/k,interpolation=cv2.INTER_NEAREST);pm=cv2.dilate(pm,np.ones((5,5),np.uint8));pt=cv2.resize(cv2.GaussianBlur(out,(0,0),k).clip(0,255).astype(np.uint8),(pm.shape[1],pm.shape[0]),interpolation=cv2.INTER_AREA)
    base=cv2.inpaint(pt,pm,5,cv2.INPAINT_TELEA);base=cv2.GaussianBlur(cv2.resize(base,sz,interpolation=cv2.INTER_CUBIC).astype(np.float32),(0,0),k*1.5)
    out=out*(1-a)+np.clip(base*r/np.maximum(f,8),0,255)*a
cv2.imwrite(sys.argv[3],out.clip(0,255).astype(np.uint8))
