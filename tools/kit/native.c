// preview rasteriser and ambient occlusion for the model tools
// gcc -O3 -march=native -ffast-math -shared -fPIC -o native.so native.c -lm
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

typedef struct { float x,y,z; } V3;
static inline V3 sub(V3 a,V3 b){return (V3){a.x-b.x,a.y-b.y,a.z-b.z};}
static inline float dot(V3 a,V3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}

// quads: n*4*3 positions (world), uv: n*4*2 (texels), normal n*3, flags n (1=emissive)
// mvp: row-major 4x4. img: w*h*3 float accum (linear 0..1), zbuf w*h
void raster(int n,const float*pos,const float*uv,const float*nrm,const int*flags,const float*tint,
            int tw,int th,const uint8_t*tex,const float*mvp,int w,int h,float*img,float*zbuf,
            float ambient,float diffuse,const float*fogc,float fogs,float foge){
  static const float L0[3]={0.16169f,0.80845f,-0.56592f},L1[3]={-0.16169f,0.80845f,0.56592f};
  for(int q=0;q<n;q++){
    float cx[4],cy[4],cw[4],iw[4];int bad=0;
    for(int k=0;k<4;k++){
      const float*p=pos+(q*4+k)*3;
      float X=mvp[0]*p[0]+mvp[1]*p[1]+mvp[2]*p[2]+mvp[3];
      float Y=mvp[4]*p[0]+mvp[5]*p[1]+mvp[6]*p[2]+mvp[7];
      float W=mvp[12]*p[0]+mvp[13]*p[1]+mvp[14]*p[2]+mvp[15];
      if(W<0.05f){bad=1;break;}
      iw[k]=1.f/W; cw[k]=W; cx[k]=(X*iw[k]*0.5f+0.5f)*w; cy[k]=(0.5f-Y*iw[k]*0.5f)*h;
    }
    if(bad)continue;
    const float*N=nrm+q*3;
    float l0=N[0]*L0[0]+N[1]*L0[1]+N[2]*L0[2],l1=N[0]*L1[0]+N[1]*L1[1]+N[2]*L1[2];
    if(l0<0)l0=0; if(l1<0)l1=0;
    float lit=(l0+l1)*diffuse+ambient; if(lit>1)lit=1;
    int em=flags[q]&1; if(em)lit=1;
    static const int T[2][3]={{0,1,2},{0,2,3}};
    for(int t=0;t<2;t++){
      int a=T[t][0],b=T[t][1],c=T[t][2];
      float area=(cx[b]-cx[a])*(cy[c]-cy[a])-(cx[c]-cx[a])*(cy[b]-cy[a]);
      if(fabsf(area)<1e-6f)continue;
      float ia=1.f/area;
      int x0=(int)floorf(fminf(cx[a],fminf(cx[b],cx[c]))),x1=(int)ceilf(fmaxf(cx[a],fmaxf(cx[b],cx[c])));
      int y0=(int)floorf(fminf(cy[a],fminf(cy[b],cy[c]))),y1=(int)ceilf(fmaxf(cy[a],fmaxf(cy[b],cy[c])));
      if(x0<0)x0=0; if(y0<0)y0=0; if(x1>w)x1=w; if(y1>h)y1=h;
      const float*ua=uv+(q*4+a)*2,*ub=uv+(q*4+b)*2,*uc=uv+(q*4+c)*2;
      for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
        float px=x+0.5f,py=y+0.5f;
        float wb=((px-cx[a])*(cy[c]-cy[a])-(cx[c]-cx[a])*(py-cy[a]))*ia;
        float wc=((cx[b]-cx[a])*(py-cy[a])-(px-cx[a])*(cy[b]-cy[a]))*ia;
        float wa=1-wb-wc;
        if(wa<-1e-4f||wb<-1e-4f||wc<-1e-4f)continue;
        float riw=wa*iw[a]+wb*iw[b]+wc*iw[c];
        float depth=1.f/riw;
        float*zb=zbuf+y*w+x;
        if(depth>=*zb-(em?0.01f:0))continue;
        float u=(wa*ua[0]*iw[a]+wb*ub[0]*iw[b]+wc*uc[0]*iw[c])*depth;
        float v=(wa*ua[1]*iw[a]+wb*ub[1]*iw[b]+wc*uc[1]*iw[c])*depth;
        int tu=(int)floorf(u),tv=(int)floorf(v);
        if(tu<0)tu=0; if(tv<0)tv=0; if(tu>=tw)tu=tw-1; if(tv>=th)tv=th-1;
        const uint8_t*tx=tex+(tv*tw+tu)*4;
        if(tx[3]<26)continue;
        *zb=depth;
        float f=(depth-fogs)/(foge-fogs); if(f<0)f=0; if(f>1)f=1; if(em)f*=0.55f;
        float*o=img+(y*w+x)*3;
        for(int k=0;k<3;k++){float cc=tx[k]/255.f*lit*(em?1.f:tint[k]); o[k]=cc*(1-f)+fogc[k]*f;}
      }
    }
  }
}

// boxes: nb * (center3, axes 3x3 (rows=unit axes), half3) = 15 floats
static inline float hitbox(const float*b,V3 o,V3 d,float maxd){
  V3 c={o.x-b[0],o.y-b[1],o.z-b[2]};
  float tmin=-1e9f,tmax=maxd;
  for(int k=0;k<3;k++){
    const float*ax=b+3+k*3; float h=b[12+k];
    float e=ax[0]*c.x+ax[1]*c.y+ax[2]*c.z, f=ax[0]*d.x+ax[1]*d.y+ax[2]*d.z;
    if(fabsf(f)>1e-7f){float i=1.f/f;float t1=(-h-e)*i,t2=(h-e)*i;if(t1>t2){float s=t1;t1=t2;t2=s;}
      if(t1>tmin)tmin=t1; if(t2<tmax)tmax=t2; if(tmin>tmax||tmax<0)return 1e9f;}
    else if(e<-h||e>h)return 1e9f;
  }
  return tmin>0?tmin:0;
}
// For every texel: point, normal, owner box. out: ao 0..1 (1=open), inside flag
void bake_ao(int nt,const float*p,const float*nn,const int*owner,int nb,const float*boxes,const float*brad,
             int nr,const float*dirs,float maxd,float*ao,uint8_t*inside){
  int*cand=(int*)malloc(sizeof(int)*nb);
  int last=-1,nc=0; float lcx=0,lcy=0,lcz=0;
  for(int i=0;i<nt;i++){
    V3 P={p[i*3],p[i*3+1],p[i*3+2]},N={nn[i*3],nn[i*3+1],nn[i*3+2]};
    if(owner[i]!=last||fabsf(P.x-lcx)+fabsf(P.y-lcy)+fabsf(P.z-lcz)>2.f){
      last=owner[i];lcx=P.x;lcy=P.y;lcz=P.z;nc=0;
      for(int b=0;b<nb;b++){const float*B=boxes+b*15;float dx=B[0]-P.x,dy=B[1]-P.y,dz=B[2]-P.z;
        float r=brad[b]+maxd+2.f; if(dx*dx+dy*dy+dz*dz<r*r)cand[nc++]=b;}
    }
    V3 O={P.x+N.x*0.04f,P.y+N.y*0.04f,P.z+N.z*0.04f};
    // tangent frame
    V3 up=fabsf(N.y)<0.9f?(V3){0,1,0}:(V3){1,0,0};
    V3 T={up.y*N.z-up.z*N.y,up.z*N.x-up.x*N.z,up.x*N.y-up.y*N.x};
    float tl=1.f/sqrtf(dot(T,T)); T.x*=tl;T.y*=tl;T.z*=tl;
    V3 B={N.y*T.z-N.z*T.y,N.z*T.x-N.x*T.z,N.x*T.y-N.y*T.x};
    int in=0;
    for(int c=0;c<nc&&!in;c++){ if(cand[c]==owner[i])continue; const float*bb=boxes+cand[c]*15;
      float ex=O.x-bb[0],ey=O.y-bb[1],ez=O.z-bb[2];int ok=1;
      for(int k=0;k<3;k++){const float*ax=bb+3+k*3;float e=ax[0]*ex+ax[1]*ey+ax[2]*ez;if(fabsf(e)>bb[12+k]-0.02f){ok=0;break;}}
      if(ok)in=1; }
    inside[i]=in;
    if(in){ao[i]=0;continue;}
    float occ=0;
    for(int r=0;r<nr;r++){
      const float*d=dirs+r*3;
      V3 D={T.x*d[0]+B.x*d[1]+N.x*d[2],T.y*d[0]+B.y*d[1]+N.y*d[2],T.z*d[0]+B.z*d[1]+N.z*d[2]};
      float best=maxd;
      for(int c=0;c<nc;c++){ if(cand[c]==owner[i])continue; float t=hitbox(boxes+cand[c]*15,O,D,best); if(t<best)best=t; if(best<=0.01f)break; }
      if(best<maxd){float k=1.f-best/maxd; occ+=k*(2.f-k);}   // near hits weigh more
    }
    ao[i]=1.f-occ/nr;
  }
  free(cand);
}
