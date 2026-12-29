"""couleur.py piece_detouree.webp image.png sortie.png  Recale la teinte du vêtement généré sur celle de la vraie photo (vêtement coloré uni)."""
import sys,cv2,numpy as np
from PIL import Image
r=np.asarray(Image.open(sys.argv[1]).convert('RGBA'));v=cv2.cvtColor(r[...,:3].astype(np.float32)/255,cv2.COLOR_RGB2LAB)[r[...,3]>250];ref=np.median(v[np.hypot(v[:,1],v[:,2])>18],0)
g=np.asarray(Image.open(sys.argv[2]).convert('RGB')).astype(np.float32)/255;L=cv2.cvtColor(g,cv2.COLOR_RGB2LAB)
def med(L):
    h=np.arctan2(L[...,2],L[...,1]);t=np.arctan2(ref[2],ref[1]);d=np.abs(np.angle(np.exp(1j*(h-t))));c=np.hypot(L[...,1],L[...,2]);return np.clip((c-10)/14,0,1)*np.clip((.75-d)/.25,0,1)
m=cv2.GaussianBlur(med(L),(0,0),1);now=np.median(L[m>.9],0);print('réel',ref.round(),'généré',now.round())
k=np.hypot(*ref[1:])/np.hypot(*now[1:]);a=np.arctan2(ref[2],ref[1])-np.arctan2(now[2],now[1]);A,B=L[...,1]*k,L[...,2]*k
C=np.hypot(A,B);h=np.arctan2(A*np.sin(a)+B*np.cos(a),A*np.cos(a)-B*np.sin(a));t=np.arctan2(ref[2],ref[1]);h=t+.2*np.angle(np.exp(1j*(h-t)))-.1;N=np.dstack([np.clip(L[...,0]*((ref[0]+3)/now[0]),0,100),C*np.cos(h),C*np.sin(h)]);o=L*(1-m[...,None])+N*m[...,None]
Image.fromarray((cv2.cvtColor(o.astype(np.float32),cv2.COLOR_LAB2RGB).clip(0,1)*255).astype(np.uint8)).save(sys.argv[3])
