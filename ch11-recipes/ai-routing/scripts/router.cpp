// Grid maze router with negotiated rip-up (PathFinder style), written for this board.
// usage: router geom.txt plan.txt out.txt seed [iters]            negotiate from nothing
//        router geom.txt plan.txt out.txt seed seconds start.txt    improve a finished result
//        router geom.txt plan.txt out.txt seed iters start.txt warm negotiate again from a result, after a change of plan
#include <bits/stdc++.h>
using namespace std;
typedef vector<array<double,2>> Poly;
const double R=.05,X0=99.5,Y0=79.5,CLR=.15; const int NX=1021,NY=551,N=NX*NY,K=6; const double HW[K]={.075,.1,.125,.15,.2,.3}; const int VIA=5;
static int16_t fix_[K][2][N]; static uint16_t occ[K][2][N]; static float hist_[2][N]; static uint8_t body[N], outside_[N];
struct Nd{float d;int p,s,dir;}; static Nd nd[2*N*9]; int curStamp=0; static int srcSt[2*N],tgtSt[2*N]; int ts=0;
double cx(int c){return X0+(c%NX)*R;} double cy(int c){return Y0+(c/NX)*R;}
int cellAt(double x,double y){return (int)lround((y-Y0)/R)*NX+(int)lround((x-X0)/R);}
double segd(double px,double py,double ax,double ay,double bx,double by){double dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy,t=l>0?((px-ax)*dx+(py-ay)*dy)/l:0;t=max(0.,min(1.,t));return hypot(px-ax-t*dx,py-ay-t*dy);}
bool inside(const Poly&p,double x,double y){bool r=false;for(size_t i=0,j=p.size()-1;i<p.size();j=i++)if((p[i][1]>y)!=(p[j][1]>y)&&x<(p[j][0]-p[i][0])*(y-p[i][1])/(p[j][1]-p[i][1])+p[i][0])r=!r;return r;}
double bord(const Poly&p,double x,double y){double d=1e9;for(size_t i=0,j=p.size()-1;i<p.size();j=i++)d=min(d,segd(x,y,p[j][0],p[j][1],p[i][0],p[i][1]));return d;}
struct Pad{string ref,num;int net,l;double x,y;Poly p;double x0,y0,x1,y1;}; struct Seg{int net,l;double w,ax,ay,bx,by;}; struct Via{int net;double x,y;};
vector<Pad> pads;vector<Seg> segs;vector<Via> vias;map<int,double> width;map<int,string> name;
void put(int k,int l,int c,int net){int16_t&f=fix_[k][l][c];if(net<0)f=-1;else if(f==0)f=net;else if(f!=net)f=-1;}
template<class D> void stampFix(int net,int l,double x0,double y0,double x1,double y1,double clr,D d,bool viaAll){
  double m=clr+.35;int i0=max(0,(int)floor((x0-m-X0)/R)),i1=min(NX-1,(int)ceil((x1+m-X0)/R)),j0=max(0,(int)floor((y0-m-Y0)/R)),j1=min(NY-1,(int)ceil((y1+m-Y0)/R));
  for(int j=j0;j<=j1;j++)for(int i=i0;i<=i1;i++){int c=j*NX+i;double q=d(cx(c),cy(c));for(int k=0;k<K;k++)if(q<clr+HW[k]-1e-6)put(k,l,c,net);if(viaAll&&q<HW[VIA]+.07)put(VIA,l,c,-1);}}
struct Stub{int grp;bool ev;vector<int> p;};struct Route{int net,w;vector<vector<int>> paths;vector<int> vias;vector<Stub> stubs;};
int kOf(double w){for(int k=0;k<K;k++)if(HW[k]*2>=w-1e-9)return k;return 4;}
static vector<pair<int,int>> disk[K][K];
void soft(const Route&r,int s){for(auto&p:r.paths)for(int lc:p){int l=lc/N,c=lc%N;for(int k=0;k<K;k++)for(auto&o:disk[r.w][k]){int i=c%NX+o.first,j=c/NX+o.second;if(i>=0&&j>=0&&i<NX&&j<NY)occ[k][l][j*NX+i]+=s;}}
 for(int c:r.vias)for(int l=0;l<2;l++)for(int k=0;k<K;k++)for(auto&o:disk[VIA][k]){int i=c%NX+o.first,j=c/NX+o.second;if(i>=0&&j>=0&&i<NX&&j<NY)occ[k][l][j*NX+i]+=s;}}
bool island(int c){return cx(c)>138.0&&cy(c)<90.0;}
bool plane(int c){double x=cx(c),y=cy(c);if(x>137.6&&y<90.4)return false;if(y>96.3&&y<102.7&&((x>106.8&&x<110.7)||(x>122.45&&x<125.7)))return false;return true;}
double BACK=4,VCOST=40;
const int DX[8]={1,1,0,-1,-1,-1,0,1},DY[8]={0,1,1,1,0,-1,-1,-1};
struct Net{int id;vector<vector<int>> groups;vector<char> grounded;};
float HWT=1.25;bool fast=true; // fast: one state per cell while negotiating, one per cell and direction in the final pass
inline int SL(int s){return fast?s/9:s;}
double pres=2;bool keepStubs=true;
// returns path (lc list) from a source to a target; gnd: the target is any legal via site over the back plane
bool search(int net,int k,bool isl,bool gnd,const vector<int>&src,const vector<int>&tgt,const vector<int>&ownVias,vector<int>&path,bool&endVia){
  curStamp++;ts++;double bx0=1e9,bx1=-1e9,by0=1e9,by1=-1e9;
  for(int t:tgt){tgtSt[t]=ts;int c=t%N;bx0=min(bx0,(double)(c%NX));bx1=max(bx1,(double)(c%NX));by0=min(by0,(double)(c/NX));by1=max(by1,(double)(c/NX));}
  static float H[N]; // octile distance to the nearest target (two-pass distance transform)
  if(!gnd){fill(H,H+N,1e9f);for(int t:tgt)H[t%N]=0;
    for(int j=0;j<NY;j++)for(int i=0;i<NX;i++){float&v=H[j*NX+i];if(i)v=min(v,(&v)[-1]+1);if(j){v=min(v,(&v)[-NX]+1);if(i)v=min(v,(&v)[-NX-1]+1.414f);if(i<NX-1)v=min(v,(&v)[-NX+1]+1.414f);}}
    for(int j=NY-1;j>=0;j--)for(int i=NX-1;i>=0;i--){float&v=H[j*NX+i];if(i<NX-1)v=min(v,(&v)[1]+1);if(j<NY-1){v=min(v,(&v)[NX]+1);if(i)v=min(v,(&v)[NX-1]+1.414f);if(i<NX-1)v=min(v,(&v)[NX+1]+1.414f);}}}
  auto h=[&](int c)->float{return gnd?0:H[c]*HWT;};
  typedef pair<float,int> P;priority_queue<P,vector<P>,greater<P>> q;
  auto relax=[&](int s,float d,int pr){Nd&q_=nd[SL(s)];if(q_.s!=curStamp||d<q_.d-1e-5){q_={d,pr,curStamp,s%9};q.push({d+h((s/9)%N),s});}};
  for(int s:src)relax(s*9+8,0,-1);
  auto viaOK=[&](int c,double&extra){extra=0;for(int l=0;l<2;l++){int f=fix_[VIA][l][c];if(f!=0&&f!=net)return false;if(occ[VIA][l][c])extra+=pres*8+hist_[l][c];}
    for(int v:ownVias){double d=hypot(cx(v)-cx(c),cy(v)-cy(c));if(d<.62)return false;}return true;};
  while(!q.empty()){auto [f,s]=q.top();q.pop();int lc=s/9,dir=s%9,l=lc/N,c=lc%N;float d=nd[SL(s)].d;if(fast&&nd[s/9].dir!=dir)continue;if(f>d+h(c)+1e-3)continue;
    double ex;bool hit=tgtSt[lc]==ts;endVia=false;
    if(!hit&&gnd&&l==0&&plane(c)&&nd[SL(s)].p!=-1&&viaOK(c,ex)&&ex==0){hit=true;endVia=true;}
    if(!hit&&gnd&&l==0&&plane(c)&&nd[SL(s)].p!=-1&&viaOK(c,ex)&&pres<50){ // contested via site: accept at a price
      if(ex<30){hit=true;endVia=true;} }
    if(hit){path.clear();for(int x=s;x!=-1;x=nd[SL(x)].p)path.push_back(x/9);reverse(path.begin(),path.end());return true;}
    for(int e=0;e<8;e++){if(dir<8){int t=abs(e-dir);t=min(t,8-t);if(t>1)continue;}
      int i=c%NX+DX[e],j=c/NX+DY[e];if(i<0||j<0||i>=NX||j>=NY)continue;int n=j*NX+i;if(island(n)!=isl)continue;int fx=fix_[k][l][n];if(fx!=0&&fx!=net)continue;
      double m=(l==1)?(isl?1.15:BACK):(body[n]&&!isl?1.4:1.0);int f2=fix_[min(k+2,4)][l][n];if(f2!=0&&f2!=net)m*=1.25;
      double st=(e&1)?1.414:1;double cost=st*(m+hist_[l][n]+(occ[k][l][n]?pres:0));if(dir<8&&e!=dir)cost+=1.0;
      relax((l*N+n)*9+e,d+cost,s);}
    if(!gnd&&dir!=8){double ex2;if(viaOK(c,ex2))relax(((1-l)*N+c)*9+8,d+(isl?20:VCOST)+ex2,s);}
    else if(!gnd&&nd[SL(s)].p==-1){/* a source under a pad: no via in pad */}
  }return false;}
int main(int ac,char**av){
  ifstream g(av[1]);string ln;int seed=atoi(av[4]),iters=ac>5?atoi(av[5]):60;mt19937 rng(seed);if(seed%4==1)BACK=3;if(seed%4==2)BACK=5;if(seed%4==3)VCOST=60;
  auto rd=[&](istringstream&s){int n;s>>n;Poly p(n);for(auto&a:p)s>>a[0]>>a[1];return p;};
  for(int a=0;a<K;a++)for(int b=0;b<K;b++){double r=HW[a]+HW[b]+CLR-1e-6;int m=ceil(r/R);for(int j=-m;j<=m;j++)for(int i=-m;i<=m;i++)if(hypot(i,j)*R<r)disk[a][b].push_back({i,j});}
  bool first=true;
  while(getline(g,ln)){istringstream s(ln);string t;s>>t;
    if(t=="NET"){int c;string n;s>>c>>n;name[c]=n;}
    else if(t=="PAD"){Pad p;s>>p.ref>>p.num>>p.net>>p.l>>p.x>>p.y;p.p=rd(s);p.x0=p.y0=1e9;p.x1=p.y1=-1e9;for(auto&a:p.p){p.x0=min(p.x0,a[0]);p.x1=max(p.x1,a[0]);p.y0=min(p.y0,a[1]);p.y1=max(p.y1,a[1]);}pads.push_back(p);
      stampFix(p.net?p.net:-1,p.l,p.x0,p.y0,p.x1,p.y1,CLR,[&](double x,double y){return inside(p.p,x,y)?0.:bord(p.p,x,y);},true);}
    else if(t=="HOLE"){int np;double x,y,d;s>>np>>x>>y>>d;if(np)for(int l=0;l<2;l++)stampFix(-1,l,x-d/2,y-d/2,x+d/2,y+d/2,.255,[&](double a,double b){return hypot(a-x,b-y)-d/2;},false);}
    else if(t=="BODY"){string r;double a,b,c,d;s>>r>>a>>b>>c>>d;if(r[0]=='R'||r[0]=='C'||r[0]=='D'||r[0]=='Y'||r[0]=='F'||r[0]=='L')for(int q=0;q<N;q++)if(cx(q)>a&&cx(q)<c&&cy(q)>b&&cy(q)<d)body[q]=1;}
    else if(t=="KEEP"){int l;s>>l;Poly p=rd(s);double x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;for(auto&a:p){x0=min(x0,a[0]);x1=max(x1,a[0]);y0=min(y0,a[1]);y1=max(y1,a[1]);}stampFix(-1,l,x0,y0,x1,y1,.01,[&](double x,double y){return inside(p,x,y)?0.:bord(p,x,y);},false);}
    else if(t=="EDGE"){Poly p=rd(s);for(int l=0;l<2;l++)for(size_t i=0,j=p.size()-1;i<p.size();j=i++){double ax=p[j][0],ay=p[j][1],bx=p[i][0],by=p[i][1];stampFix(-1,l,min(ax,bx),min(ay,by),max(ax,bx),max(ay,by),.31,[&](double x,double y){return segd(x,y,ax,ay,bx,by);},false);}
      for(int c=0;c<N;c++){bool in=inside(p,cx(c),cy(c));if(first?!in:in)for(int k=0;k<K;k++)for(int l=0;l<2;l++)fix_[k][l][c]=-1;}first=false;}}
  ifstream pf(av[2]);while(getline(pf,ln)){istringstream s(ln);string t;s>>t;
    if(t=="WIDTH"){int c;double w;s>>c>>w;width[c]=w;}
    else if(t=="FIX"){Seg z;s>>z.net>>z.l>>z.w>>z.ax>>z.ay>>z.bx>>z.by;segs.push_back(z);stampFix(z.net,z.l,min(z.ax,z.bx),min(z.ay,z.by),max(z.ax,z.bx),max(z.ay,z.by),CLR+z.w/2,[&](double x,double y){return segd(x,y,z.ax,z.ay,z.bx,z.by);},false);}
    else if(t=="OWN"){int n,l;double a,b,c,d;s>>n>>l>>a>>b>>c>>d;for(int q=0;q<N;q++)if(cx(q)>=a&&cx(q)<=c&&cy(q)>=b&&cy(q)<=d)for(int k=0;k<K;k++)put(k,l,q,n);}
    else if(t=="FIXVIA"){Via v;s>>v.net>>v.x>>v.y;vias.push_back(v);for(int l=0;l<2;l++)stampFix(v.net,l,v.x,v.y,v.x,v.y,CLR+.3,[&](double x,double y){return hypot(x-v.x,y-v.y);},false);}}
  // connected groups per net
  vector<Net> nets;
  for(auto&[id,nm]:name){if(!id)continue;struct It{int t,i;};vector<It> it;for(int i=0;i<(int)pads.size();i++)if(pads[i].net==id)it.push_back({0,i});for(int i=0;i<(int)segs.size();i++)if(segs[i].net==id)it.push_back({1,i});for(int i=0;i<(int)vias.size();i++)if(vias[i].net==id)it.push_back({2,i});
    int n=it.size();if(n<2)continue;vector<int> u(n);iota(u.begin(),u.end(),0);function<int(int)> fd=[&](int a){return u[a]==a?a:u[a]=fd(u[a]);};
    auto touch=[&](It a,It b){if(a.t>b.t)swap(a,b);
      if(a.t==0&&b.t==0){auto&p=pads[a.i],&q=pads[b.i];return p.ref==q.ref&&p.num==q.num&&hypot(p.x-q.x,p.y-q.y)<.01;}
      if(a.t==0&&b.t==1){auto&p=pads[a.i];auto&z=segs[b.i];if(p.l!=z.l)return false;for(int i=0;i<=20;i++){double f=i/20.;if(inside(p.p,z.ax+f*(z.bx-z.ax),z.ay+f*(z.by-z.ay)))return true;}return false;}
      if(a.t==0){auto&v=vias[b.i];return inside(pads[a.i].p,v.x,v.y);}
      if(a.t==1&&b.t==1){auto&p=segs[a.i],&q=segs[b.i];if(p.l!=q.l)return false;double d=min({segd(p.ax,p.ay,q.ax,q.ay,q.bx,q.by),segd(p.bx,p.by,q.ax,q.ay,q.bx,q.by),segd(q.ax,q.ay,p.ax,p.ay,p.bx,p.by),segd(q.bx,q.by,p.ax,p.ay,p.bx,p.by)});return d<.03;}
      if(a.t==1){auto&z=segs[a.i];auto&v=vias[b.i];return segd(v.x,v.y,z.ax,z.ay,z.bx,z.by)<.12;}return false;};
    for(int i=0;i<n;i++)for(int j=0;j<i;j++)if(touch(it[i],it[j]))u[fd(i)]=fd(j);
    map<int,vector<int>> gr;for(int i=0;i<n;i++)gr[fd(i)].push_back(i);if(gr.size()<2)continue;Net T;T.id=id;int k=kOf(width[id]);
    for(auto&[r,m]:gr){set<int> cs;bool gd=false;for(int i:m){if(it[i].t==0){auto&p=pads[it[i].i];double hm=min(p.x1-p.x0,p.y1-p.y0)/2,need=min(HW[k],hm-.03);need=max(need,min(hm-.03,.2));
          if(p.l==1&&p.ref=="BAT1"&&p.num=="2")gd=true;
          for(int c=max(0,cellAt(p.x0,p.y0)-0);c<N;c++){double x=cx(c),y=cy(c);if(y>p.y1)break;if(x<p.x0||x>p.x1)continue;if(inside(p.p,x,y)&&bord(p.p,x,y)>=need-1e-6){int fx=fix_[k][p.l][c];if(fx==id||fx==0)cs.insert(p.l*N+c);else if(hypot(x-p.x,y-p.y)<.04)cs.insert(p.l*N+c);}}}
        else if(it[i].t==1){auto&z=segs[it[i].i];double L=hypot(z.bx-z.ax,z.by-z.ay);int q=ceil(L/R*2)+1;for(int a=0;a<=q;a++){double f=(double)a/q,x=z.ax+f*(z.bx-z.ax),y=z.ay+f*(z.by-z.ay);int c=cellAt(x,y);if(hypot(cx(c)-x,cy(c)-y)<.03)cs.insert(z.l*N+c);if(z.l==1&&plane(c))gd=true;}}
        else {auto&v=vias[it[i].i];int c=cellAt(v.x,v.y);cs.insert(c);cs.insert(N+c);if(plane(c))gd=true;}}
      if(cs.empty()&&id)fprintf(stderr,"no cells net %s\n",nm.c_str());T.groups.push_back(vector<int>(cs.begin(),cs.end()));T.grounded.push_back(gd);}
    nets.push_back(T);}
  vector<Route> rt(nets.size());vector<int> ord(nets.size());iota(ord.begin(),ord.end(),0);shuffle(ord.begin(),ord.end(),rng);
  stable_sort(ord.begin(),ord.end(),[&](int a,int b){return (name[nets[a].id]=="GND")>(name[nets[b].id]=="GND");});
  int fails=0;vector<string> failn;
  auto routeNet=[&](int ni){Net&T=nets[ni];Route&r=rt[ni];vector<Stub> old=r.stubs;r=Route{T.id,kOf(width[T.id]),{},{},{}};bool G=name[T.id]=="GND";vector<int> own;for(auto&v:vias)if(v.net==T.id)own.push_back(cellAt(v.x,v.y));int bad=0;
    for(int pass=0;pass<2;pass++){vector<vector<int>> gs;vector<int> gi;for(size_t i=0;i<T.groups.size();i++){vector<int> f;for(int lc:T.groups[i])if(island(lc%N)==(pass==1))f.push_back(lc);if(f.size()){gs.push_back(f);gi.push_back(i);}}
      auto commit=[&](vector<int>&p,bool ev){vector<int> cur;for(size_t i=0;i<p.size();i++){if(i&&p[i]/N!=p[i-1]/N){r.vias.push_back(p[i]%N);own.push_back(p[i]%N);r.paths.push_back(cur);cur.clear();}cur.push_back(p[i]);}r.paths.push_back(cur);if(ev){r.vias.push_back(p.back()%N);own.push_back(p.back()%N);}};
      if(G&&pass==0){vector<int> gnd;vector<int> todo;for(size_t i=0;i<gs.size();i++)if(T.grounded[gi[i]]){for(int c:gs[i])if(c<N)gnd.push_back(c);}else todo.push_back(i);
        // stubs that end in their own via and have no conflict stay as they are
        set<int> kept;if(keepStubs)for(auto&s:old)if(s.ev){int c=s.p.back()%N;bool ok=!occ[VIA][0][c]&&!occ[VIA][1][c];for(int lc:s.p)if(occ[r.w][lc/N][lc%N])ok=false;if(ok){kept.insert(s.grp);r.stubs.push_back(s);commit(s.p,true);for(int q:s.p)if(q<N)gnd.push_back(q);for(int q:gs[s.grp])gnd.push_back(q);}}
        for(int i:todo){if(kept.count(i))continue;vector<int> p;bool ev;if(!search(T.id,r.w,false,true,gs[i],gnd,own,p,ev)){ if(!search(T.id,1,false,true,gs[i],gnd,own,p,ev)){bad++;fprintf(stderr,"GND fail at %.2f %.2f\n",cx(gs[i][0]%N),cy(gs[i][0]%N));continue;}}commit(p,ev);r.stubs.push_back({i,ev,p});for(int c:p)if(c<N)gnd.push_back(c);for(int c:gs[i])gnd.push_back(c);}
      }else{ if(gs.size()<2)continue;vector<char> dn(gs.size(),0);int s0=0;dn[s0]=1;vector<int> tree=gs[s0];
        for(size_t n=1;n<gs.size();n++){vector<int> tg;for(size_t i=0;i<gs.size();i++)if(!dn[i])tg.insert(tg.end(),gs[i].begin(),gs[i].end());vector<int> p;bool ev;if(!search(T.id,r.w,pass==1,false,tree,tg,own,p,ev)){bad++;fprintf(stderr,"fail %s pass %d left %zu:",name[T.id].c_str(),pass,gs.size()-n);for(size_t i=0;i<gs.size();i++)if(!dn[i])fprintf(stderr," (%.2f %.2f L%d)",cx(gs[i][0]%N),cy(gs[i][0]%N),gs[i][0]/N);fprintf(stderr,"\n");break;}
          commit(p,false);for(int c:p)tree.push_back(c);for(size_t i=0;i<gs.size();i++)if(!dn[i]&&find(gs[i].begin(),gs[i].end(),p.back())!=gs[i].end()){dn[i]=1;tree.insert(tree.end(),gs[i].begin(),gs[i].end());}}}}
    return bad;};
  auto conflicts=[&](Route&r,bool mark){int n=0;soft(r,-1);for(auto&p:r.paths)for(int lc:p){int l=lc/N,c=lc%N;if(occ[r.w][l][c]){n++;if(mark)hist_[l][c]+=.6;}}for(int c:r.vias)for(int l=0;l<2;l++)if(occ[VIA][l][c]){n++;if(mark)hist_[l][c]+=3;}soft(r,1);return n;};
  int it=0;int total=0;int nbad=0;bool improve=ac>6;vector<char> badn(nets.size(),0);
  map<int,int> idx;bool warm=ac>7;if(warm)improve=false;
  if(ac>6){
    for(size_t i=0;i<nets.size();i++){idx[nets[i].id]=i;rt[i]=Route{nets[i].id,kOf(width[nets[i].id]),{},{},{}};}
    ifstream sf(av[6]);string a;while(sf>>a){int n;sf>>n;if(a=="VIA"){double x,y;sf>>x>>y;rt[idx[n]].vias.push_back(cellAt(x,y));}
      else{int l;double w,x1,y1,x2,y2;sf>>l>>w>>x1>>y1>>x2>>y2;int c1=cellAt(x1,y1),c2=cellAt(x2,y2),q=max(abs(c2%NX-c1%NX),abs(c2/NX-c1/NX));int st=((c2/NX-c1/NX)/max(q,1))*NX+(c2%NX-c1%NX)/max(q,1);vector<int> pth;for(int i=0;i<=q;i++)pth.push_back(l*N+c1+i*st);rt[idx[n]].paths.push_back(pth);}}
  }
  if(warm){for(auto&r:rt)soft(r,1);for(size_t i=0;i<rt.size();i++)for(auto&p:rt[i].paths)for(int lc:p){int f=fix_[rt[i].w][lc/N][lc%N];if(f&&f!=rt[i].net)badn[i]=1;}for(size_t i=0;i<rt.size();i++)if(badn[i])fprintf(stderr,"must move: %s\n",name[rt[i].net].c_str());}
  if(!improve)for(it=warm;it<iters;it++){total=0;nbad=0;for(int i:ord){if(it&&it%15!=14&&!badn[i]&&!conflicts(rt[i],false))continue;if(it)soft(rt[i],-1);badn[i]=routeNet(i);soft(rt[i],1);}
    string who;for(int i:ord){int c=conflicts(rt[i],true);if(c){total+=c;who+=" "+name[nets[i].id];}nbad+=badn[i];}
    fprintf(stderr,"seed %d it %d conflicts %d fails %d%s\n",seed,it,total,nbad,total<400?who.c_str():"");pres=min(pres*1.35,60.);if(!total)break;}
  // tidy: with everything else fixed, reroute every net once at full price
  if(improve){
    for(auto&r:rt)soft(r,1);
    pres=1e6;keepStubs=false;HWT=1.0;fast=false;int gi=-1;for(auto&[id,i]:idx)if(name[id]=="GND")gi=i;int gid=rt[gi].net;static int lab[N];
    // the back zone is estimated as the cells 0.3 mm or more (0.2 clearance + half the minimum width) from foreign copper
    auto planeCost=[&](int&pieces){soft(rt[gi],-1);memset(lab,0,sizeof lab);vector<int> ar;vector<int> st;auto fr=[&](int c){int f=fix_[3][1][c];return !lab[c]&&!occ[3][1][c]&&(f==0||f==gid)&&plane(c);};
      for(int c=0;c<N;c++)if(fr(c)){int A=0;lab[c]=1;st.push_back(c);while(st.size()){int q=st.back();st.pop_back();A++;for(int d:{1,-1,NX,-NX})if(q+d>=0&&q+d<N&&fr(q+d)){lab[q+d]=1;st.push_back(q+d);}}ar.push_back(A);}
      soft(rt[gi],1);sort(ar.rbegin(),ar.rend());pieces=0;double s=0;for(size_t i=0;i<ar.size();i++)if(ar[i]>60){pieces++;if(i)s+=40+ar[i]*R*R*2;}return s;};
    auto lenCost=[&](Route&r){double s=0;for(auto&p:r.paths){double L=0;int b=0;for(size_t i=1;i<p.size();i++){int d=abs(p[i]%N-p[i-1]%N);L+=(d==1||d==NX)?R:R*1.414;if(i>1&&p[i]-p[i-1]!=p[i-1]-p[i-2])b++;}s+=L*((p[0]/N&&!island(p[0]%N))?3.5:1)+b*.15;}return s+r.vias.size()*(name[r.net]=="GND"?.3:2.0);};
    auto score=[&](int&pc){double s=planeCost(pc);for(auto&r:rt)s+=lenCost(r);return s;};
    int pc;double cur=score(pc);printf("start %.1f pieces %d\n",cur,pc);auto t0=chrono::steady_clock::now();int tries=0,acc=0;double bestS=cur;vector<Route> best=rt;int bestP=pc;
    vector<array<double,4>> bb(rt.size());auto box=[&](int i){array<double,4> b={1e9,1e9,-1e9,-1e9};for(auto&g:nets[i].groups)for(int lc:g){double x=cx(lc%N),y=cy(lc%N);b[0]=min(b[0],x);b[1]=min(b[1],y);b[2]=max(b[2],x);b[3]=max(b[3],y);}return b;};for(size_t i=0;i<rt.size();i++)bb[i]=box(i);
    while(chrono::duration<double>(chrono::steady_clock::now()-t0).count()<iters){tries++;int k=1+rng()%5;double temp=2.5*max(0.,1-1.25*chrono::duration<double>(chrono::steady_clock::now()-t0).count()/iters);vector<int> v;v.push_back(rng()%rt.size());
      for(int t=0;(int)v.size()<k&&t<50;t++){int j=rng()%rt.size();auto&a=bb[v[0]],&b=bb[j];if(find(v.begin(),v.end(),j)==v.end()&&a[0]<b[2]&&b[0]<a[2]&&a[1]<b[3]&&b[1]<a[3])v.push_back(j);}
      const double bs[4]={3,4,6,9},vs[4]={25,40,60,90};BACK=bs[rng()%4];VCOST=vs[rng()%4];fast=rng()%8!=0;
      vector<array<int,5>> nz;for(int q=rng()%4;q>0;q--){int i=v[0];int x=(bb[i][0]+(bb[i][2]-bb[i][0])*(rng()%100)/100.-X0)/R,y=(bb[i][1]+(bb[i][3]-bb[i][1])*(rng()%100)/100.-Y0)/R,h=10+rng()%40;nz.push_back({max(0,x-h),max(0,y-h),min(NX-1,x+h),min(NY-1,y+h),(int)(rng()%3)});} // random detours
      auto noise=[&](float a){for(auto&b:nz)for(int l=0;l<2;l++)if(b[4]==2||b[4]==l)for(int j=b[1];j<=b[3];j++)for(int i=b[0];i<=b[2];i++)hist_[l][j*NX+i]=a;};noise(4);vector<Route> old;for(int i:v){old.push_back(rt[i]);soft(rt[i],-1);rt[i].paths.clear();rt[i].vias.clear();}
      bool ok=true;for(int i:v){if(ok&&routeNet(i))ok=false;soft(rt[i],1);}
      noise(0);if(ok)for(int i:v)if(conflicts(rt[i],false)){ok=false;break;}
      double s=1e18;int p2;if(ok)s=score(p2);
      if(ok&&s<=cur+1e-6-temp*log((rng()%10000+1)/10001.)){if(s<cur-1e-6)acc++;cur=s;pc=p2;if(cur<bestS-1e-6){bestS=cur;best=rt;bestP=pc;}}else{for(int i:v)soft(rt[i],-1);for(size_t q=0;q<v.size();q++){rt[v[q]]=old[q];soft(rt[v[q]],1);}}}
    for(auto&r:rt)soft(r,-1);rt=best;for(auto&r:rt)soft(r,1);cur=bestS;pc=bestP;
    printf("end %.1f pieces %d tries %d accepted %d\n",cur,pc,tries,acc);
  } else if(!total){pres=1e6;keepStubs=false;HWT=1.0;fast=false;for(int rep=0;rep<2;rep++)for(int i:ord){soft(rt[i],-1);Route old=rt[i];int b=routeNet(i);soft(rt[i],1);if(b>badn[i]||conflicts(rt[i],false)){soft(rt[i],-1);rt[i]=old;soft(rt[i],1);}else badn[i]=b;}}
  if(total)for(int i:ord){Route&r=rt[i];soft(r,-1);for(auto&p:r.paths){int last=-99,q=0;for(int lc:p){int l=lc/N,c=lc%N;q++;if(occ[r.w][l][c]&&q-last>12){last=q;fprintf(stderr,"  X %s L%d %.2f %.2f\n",name[nets[i].id].c_str(),l,cx(c),cy(c));}}}soft(r,1);}
  total=0;nbad=0;int nv=0;double lb=0,lf=0;ofstream o(av[3]);
  for(size_t i=0;i<rt.size();i++){total+=conflicts(rt[i],false);nbad+=badn[i];for(int c:rt[i].vias){nv++;o<<"VIA "<<rt[i].net<<" "<<cx(c)<<" "<<cy(c)<<"\n";}
    for(auto&p:rt[i].paths){size_t a=0;for(size_t b=1;b<p.size();b++){bool end=b+1==p.size()||(p[b+1]-p[b]!=p[b]-p[b-1]);double L=hypot(cx(p[b]%N)-cx(p[b-1]%N),cy(p[b]%N)-cy(p[b-1]%N));(p[b]/N?lb:lf)+=L;if(end){o<<"SEG "<<rt[i].net<<" "<<p[a]/N<<" "<<HW[rt[i].w]*2<<" "<<cx(p[a]%N)<<" "<<cy(p[a]%N)<<" "<<cx(p[b]%N)<<" "<<cy(p[b]%N)<<"\n";a=b;}}}}
  printf("seed %d iters %d conflicts %d fails %d vias %d back %.1f front %.1f score %.1f\n",seed,it,total,nbad,nv,lb,lf,lb*3+lf+nv+total*100+nbad*1000);}
