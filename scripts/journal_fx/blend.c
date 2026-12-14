#include <stdint.h>
#include <math.h>
typedef unsigned char u8;
typedef uint16_t u16;
static inline int cap(int v,int hi){return v<0?0:v>hi?hi:v;}
static inline float clamp(float v){return v<0.f?0.f:v>1.f?1.f:v;}
void blend16(u16 *out,const u16 *fg,const u8 *a,int w,int h,int stride,int fi,int as){
 for(int y=0;y<h;y++,out+=stride,fg+=fi,a+=as){
  for(int x=0;x<w;x++){int k=a[x];
   if(k==0)continue; int j=3*x;
   for(int c=j;c<j+3;c++)out[c]=(out[c]*(255-k)+fg[c]*k+127)/255;
 }}}
void over8(u16 *out,const u8 *fg,int w,int h,int stride,int fi){
 for(int y=0;y<h;y++,out+=stride,fg+=fi){
  for(int x=0;x<w;x++){int j=4*x,k=fg[j+3];if(!k)continue;
   for(int c=0;c<3;c++)out[3*x+c]=(out[3*x+c]*(255-k)+fg[j+c]*257*k+127)/255;
 }}}
void skin(u16 *f,const u16 *g,const u8 *a,int n,float strength) {
 for(int x=0;x<n;x++){ int i=x*3;if(a[x]<120)continue;
  float r=f[i]/257.f,gr=f[i+1]/257.f,b=f[i+2]/257.f;
  if(r<74||r<gr||gr<b-10)continue;
  float skin=clamp((r-79)/52)*clamp((r-b-17)/25)*clamp((gr-b+6)/16)*clamp((r-gr-5)/18)*clamp((72-r+gr)/22)*clamp((245-gr)/42);
  if(skin<.01f)continue;
  float diff=fabsf((float)f[i+1]-(float)g[i+1])/257.f;
  float detail=clamp((19-diff)/11);
  for(int j=i;j<i+3;j++){
    float adjustment=(g[j]-f[j])*.265f*detail + (j==i?700:(j==i+1?870:960));
    f[j]=cap((int)(f[j]+skin*strength*adjustment+.5f),65535);
  }
 }}


/* Broad frontal fill with two detail bands. Coordinates are in the local eye basis.
   Respect hair, iris, brows, nostrils and lip pigment. No landmark warping. */
static inline float sq(float x){return x*x;}
static inline float smstep(float d){float t=clamp(d);return t*t*(3.f-2.f*t);}
void relight(u16 *f,const u16 *mid,const u16 *wide,const u8 *alpha,int w,int h,
             float x0,float y0,float x1,float y1,float mouthx,float mouthy,float amount,float polish) {
 float ux=x1-x0,uy=y1-y0,cx=(x0+x1)*.5f,cy=(y0+y1)*.5f;
 float dd=ux*ux+uy*uy;
 if(dd<36.f)return;
 float dist=sqrtf(dd), invd=1.f/dist;
 ux*=invd;uy*=invd;
 float mx=((mouthx-cx)*ux+(mouthy-cy)*uy)*invd;
 float md=(-(mouthx-cx)*uy+(mouthy-cy)*ux);
 if(md<dist*.72f || md>dist*1.87f){md=dist*1.18f;mx=0;}
 const float invy=1.f/md;
 for(int y=0;y<h;y++) for(int x=0;x<w;x++){
   int j=y*w+x,i=j*3;
   if(alpha[j]<80)continue;
   float X=((x-cx)*ux+(y-cy)*uy)*invd, Y=(-(x-cx)*uy+(y-cy)*ux)*invy;
   float d2=sq((X-.25f*mx)/1.49f)+sq((Y-.12f)/1.76f);
   if(d2>=1.22f)continue;
   float region=smstep((1.22f-d2)*2.45f);
   float r=f[i]/257.f,g=f[i+1]/257.f,b=f[i+2]/257.f;
   float red=r-g,depth=r-b;
   float skin=smstep((g-36.f)/58.f)*smstep((depth-11.f)/24.f)*smstep((g-b+10.f)/17.f)*smstep((red-2.f)/14.f)*smstep((100.f-red)/28.f)*smstep((253.f-g)/48.f);
   float k=skin*region*smstep((alpha[j]-80.f)/140.f);
   if(k<.002f)continue;
   float a=fabsf(X)-.50f;
   float eyes=smstep((sq(a/.344f)+sq(Y/.117f)-.39f)*.78f);
   float lips=smstep((sq((X-mx)/.614f)+sq((Y-1.f)/.241f)-.46f)*.85f);
   float nostril=smstep((sq((X-mx*.75f)/.336f)+sq((Y-.62f)/.15f)-.3f)*.94f);
   float brow=1.f-.66f*smstep(1.22f-sq(a/.42f)-sq((Y+.24f)/.128f));
   float under=smstep(1.25f-sq(a/.446f)-sq((Y-.214f)/.206f));
   float shadow=clamp((186.f-g)/87.f);
   float texture=smstep((23.f-fabsf(g-mid[i+1]/257.f))/17.f);
   float strength=amount*k*brow*(.25f+.75f*eyes)*(.28f+.72f*lips)*(.56f+.44f*nostril);
   float blend=polish*k*brow*texture*eyes*lips*nostril;
   float soften=smstep((27.f-fabsf(g-wide[i+1]/257.f))/21.f);
   float blush=smstep(1.f-sq((fabsf(X)-.74f)/.36f)-sq((Y-.46f)/.28f));
   float warmth=1.f+.06f*blush;
   float lift=(13.6f+7.f*shadow+9.5f*under+3.5f*blush)*strength*257.f;
   /* Retain part of the natural luminance texture while evening small pigment changes. */
   for(int c=0;c<3;c++){
      int z=i+c;
      float smooth=(mid[z]-f[z])*.54f + (wide[z]-mid[z])*(.20f+.09f*under)*soften;
      float tone=c==0?.87f*warmth:c==1?1.f:1.17f;
      f[z]=cap((int)(f[z]+blend*smooth+lift*tone+.5f),65535);
   }
 }
}
