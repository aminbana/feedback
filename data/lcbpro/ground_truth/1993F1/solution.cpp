#include<bits/stdc++.h>
using namespace std;
#pragma GCC optimize("Ofast,no-stack-protector,unroll-loops")
#define ALL(v) v.begin(),v.end()
#define For(i,_) for(int i=0,i##end=_;i<i##end;++i) // [0,_)
#define FOR(i,_,__) for(int i=_,i##end=__;i<i##end;++i) // [_,__)
#define Rep(i,_) for(int i=(_)-1;i>=0;--i) // [0,_)
#define REP(i,_,__) for(int i=(__)-1,i##end=_;i>=i##end;--i) // [_,__)
typedef long long ll;
typedef unsigned long long ull;
#define V vector
#define pb push_back
#define pf push_front
#define qb pop_back
#define qf pop_front
#define eb emplace_back
typedef pair<int,int> pii;
typedef pair<ll,int> pli;
#define fi first
#define se second
const int dir[4][2]={{-1,0},{0,1},{1,0},{0,-1}},inf=0x3f3f3f3f,mod=1e9+7;
const ll infl=0x3f3f3f3f3f3f3f3fll;
template<class T>inline bool ckmin(T &x,const T &y){return x>y?x=y,1:0;}
template<class T>inline bool ckmax(T &x,const T &y){return x<y?x=y,1:0;}
int init=[](){return cin.tie(nullptr)->sync_with_stdio(false),0;}();
int main(){
    int t_case=1;
    scanf("%d",&t_case);
    while(t_case--){
        int h,k,n,w;
        scanf("%d%d%d%d",&n,&k,&w,&h),h<<=1,w<<=1;
        V<char>s(n+1);
        scanf("%s",s.data()),s.qb();
        map<pii,int>cnt;
        int dx=0,dy=0;
        for(char c:s){
            dx+=(c=='L'?-1:c=='R'?1:0);
            if(dx<0)dx+=w;
            if(dx>=w)dx-=w;
            dy+=(c=='U'?1:c=='D'?-1:0);
            if(dy<0)dy+=h;
            if(dy>=h)dy-=h;
            ++cnt[{dx,dy}];
        }
        ll ans=0;
        int x=0,y=0;
        while(k--){
            ans+=cnt[{x?w-x:0,y?h-y:0}];
            x+=dx,y+=dy;
            if(x>=w)x-=w;
            if(y>=h)y-=h;
        }
        printf("%lld\n",ans);
    }
    return 0;
}