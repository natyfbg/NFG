#include <math.h>
#include <stdint.h>
static float edge(const float*a,const float*b,float x,float y){return (b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]);}
/* nearest triangle id, depth, and two barycentrics */
void gbuf(const float*P,const int32_t*C,int64_t n,int w,int h,float*D,int32_t*T,float*U,float*V){
 for(int64_t t=0;t<n;t++){const float*a=P+3*C[3*t],*b=P+3*C[3*t+1],*c=P+3*C[3*t+2];float A=edge(a,b,c[0],c[1]);if(A==0)continue;
  int x0=(int)ceilf(fminf(a[0],fminf(b[0],c[0]))-.5f),x1=(int)floorf(fmaxf(a[0],fmaxf(b[0],c[0]))-.5f),y0=(int)ceilf(fminf(a[1],fminf(b[1],c[1]))-.5f),y1=(int)floorf(fmaxf(a[1],fmaxf(b[1],c[1]))-.5f);
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=w)x1=w-1;if(y1>=h)y1=h-1;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){float px=x+.5f,py=y+.5f,u=edge(b,c,px,py)/A,v=edge(c,a,px,py)/A,q=1-u-v;if(u<-1e-5f||v<-1e-5f||q<-1e-5f)continue;float z=u*a[2]+v*b[2]+q*c[2];int64_t i=(int64_t)y*w+x;if(z>=D[i])continue;D[i]=z;T[i]=(int32_t)t;U[i]=u;V[i]=v;}}
}
