#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <windows.h>
enum{W=1280,H=720};
typedef struct{float r,g,b;}Color; typedef struct{float x,y,w,h;}Rect; typedef Color*Image;
static Color rgb(float r,float g,float b){Color c={r,g,b};return c;}
static Color mix(Color a,Color b,float t){return rgb(a.r+(b.r-a.r)*t,a.g+(b.g-a.g)*t,a.b+(b.b-a.b)*t);}
static Color add(Color a,Color b,float k){return rgb(a.r+b.r*k,a.g+b.g*k,a.b+b.b*k);}
static float clamp01(float v){return v<0?0:v>1?1:v;} static float maxf(float a,float b){return a>b?a:b;} static float minf(float a,float b){return a<b?a:b;} static float absf(float a){return a<0?0-a:a;}
static Color get(Image im,int x,int y){int cx=x<0?0:x>=W?W-1:x,cy=y<0?0:y>=H?H-1:y;return im[cy*W+cx];}
static void set(Image im,int x,int y,Color c){if(x<0||y<0||x>=W||y>=H)return;im[y*W+x]=c;}
static float rounded(Rect r,float rad,float x,float y){float dx=absf(x-r.x-r.w*0.5f)-r.w*0.5f+rad,dy=absf(y-r.y-r.h*0.5f)-r.h*0.5f+rad,ox=maxf(dx,0),oy=maxf(dy,0);return sqrtf(ox*ox+oy*oy)+minf(maxf(dx,dy),0)-rad;}
static float tower(float x,float y,float cx,float half,float top){float t=half*(0.35f+0.65f*clamp01((y-top)/260.0f));return y>top?clamp01(t-absf(x-cx)):0;}
static void wallpaper(Image im){Color top=rgb(0.16f,0.20f,0.47f),mid=rgb(0.55f,0.45f,0.75f),warm=rgb(1,0.72f,0.62f);float hz=470;
 for(int yi=0;yi<H;yi++)for(int xi=0;xi<W;xi++){float x=xi,yr=yi;int water=yr>hz;float y=water?hz-(yr-hz)*1.5f+sinf(yr*0.9f+x*0.02f)*5:yr;float t=clamp01(y/hz);
 Color c=t<0.6f?mix(top,mid,t/0.6f):mix(mid,warm,(t-0.6f)/0.4f);float cl=sinf(x*0.011f+sinf(y*0.03f)*2)*sinf(y*0.045f+x*0.004f);c=add(c,rgb(1,0.8f,0.9f),clamp01(cl-0.35f)*0.35f);
 float city=tower(x,y,660,34,90);city=maxf(city,tower(x,y,590,26,200));city=maxf(city,tower(x,y,735,30,170));city=maxf(city,tower(x,y,820,40,300));city=maxf(city,tower(x,y,500,44,320));
 float lit=((xi/4+yi/6)%3==0&&xi%4<2)?0.55f:0;c=mix(c,add(rgb(0.20f,0.25f,0.48f),rgb(1,0.85f,0.6f),lit),city*0.9f);if(water)c=mix(c,rgb(0.12f,0.14f,0.34f),0.45f);set(im,xi,yi,c);}}
static void blur_line(Image f,Image to,int line,int across,int R){int n=across?W:H;Color sum=rgb(0,0,0);for(int i=-R;i<R+1;i++)sum=add(sum,across?get(f,i,line):get(f,line,i),1);float k=1.0f/(R*2+1);
 for(int i=0;i<n;i++){Color c=rgb(sum.r*k,sum.g*k,sum.b*k);if(across){set(to,i,line,c);sum=add(add(sum,get(f,i+R+1,line),1),get(f,i-R,line),-1);}else{set(to,line,i,c);sum=add(add(sum,get(f,line,i+R+1),1),get(f,line,i-R),-1);}}}
static void blur(Image im,Image o,int R){for(int p=0;p<3;p++){for(int y=0;y<H;y++)blur_line(im,o,y,1,R);for(int x=0;x<W;x++)blur_line(o,im,x,0,R);}}
static void glass(Image im,Image soft,Rect r,float rad,Color tint,float st,float glow){
 for(int yi=(int)(r.y-40);yi<(int)(r.y+r.h+40);yi++)for(int xi=(int)(r.x-40);xi<(int)(r.x+r.w+40);xi++){float x=xi+0.5f,y=yi+0.5f,d=rounded(r,rad,x,y);Color c=get(im,xi,yi);float sh=clamp01(1-maxf(rounded(r,rad,x,y-10),0)/28);
 if(d>0)c=mix(c,rgb(0.02f,0.02f,0.10f),sh*sh*0.45f);if(glow>0){float g=clamp01(1-absf(d)/22);c=add(c,rgb(0.15f,0.45f,1),g*g*g*glow);}
 float in=clamp01(0.5f-d),ac=clamp01((y-r.y)/r.h);Color fr=add(mix(get(soft,xi,yi),tint,st),rgb(1,1,1),0.07f*(1-ac));c=mix(c,fr,in);float e=clamp01(1.2f-absf(d+0.8f));
 Color ln=mix(rgb(0.85f,0.93f,1),rgb(0.45f,0.45f,0.95f),clamp01((x-r.x)/r.w*0.5f+ac*0.5f));set(im,xi,yi,mix(c,ln,e*0.75f));}}
static double now(){LARGE_INTEGER a,f;QueryPerformanceCounter(&a);QueryPerformanceFrequency(&f);return a.QuadPart*1e6/f.QuadPart;}
int main(){Image s=calloc(W*H,12),b=calloc(W*H,12),o=calloc(W*H,12);double t=now();
#define LAP(n) printf("%s %.0f us\n",n,now()-t);t=now();
 wallpaper(s);LAP("wallpaper1") wallpaper(b);LAP("wallpaper+1") blur(b,o,9);LAP("blur") Color n=rgb(0.10f,0.12f,0.30f);
 glass(s,b,(Rect){14,80,120,540},16,n,0.45f,0);glass(s,b,(Rect){22,92,104,36},9,rgb(0.15f,0.45f,1),0.75f,0.25f);glass(s,b,(Rect){330,16,620,38},19,n,0.3f,0);glass(s,b,(Rect){160,90,400,260},16,n,0.5f,0);glass(s,b,(Rect){1000,80,262,330},16,n,0.35f,0);glass(s,b,(Rect){160,400,330,200},16,n,0.5f,0);LAP("glass6")
 double q=0;for(int i=0;i<W*H;i++)q+=s[i].r+s[i].g*3+s[i].b*7;printf("sum %.1f\n",q);}
