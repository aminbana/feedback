#include <bits/stdc++.h>
#include <random>
#include <chrono>
using namespace std;
//#pragma GCC optimize("Ofast")
//#pragma GCC optimize ("unroll-loops")
//#pragma GCC target("sse,sse2,sse3,ssse3,sse4,popcnt,abm,mmx,avx,tune=native")
typedef long long ll;
typedef long double ld;
typedef pair<int,int> pii;
typedef pair<ll,ll> pll;
typedef pair<double,double> pdd;
mt19937_64 rng(chrono::steady_clock::now().time_since_epoch().count());

template<typename T> void _do(T x){cerr<<x<<"\n";}
template<typename T,typename ...U> void _do(T x,U ...y){cerr<<x<<", ";_do(y...);}
#define dbg(...) cerr<<#__VA_ARGS__<<" = ";_do(__VA_ARGS__);

const int MOD1=1e9+7;
const int MOD2=998244353;
const ll INF=4e18;

ll fpow(ll a,ll b,ll m)
{
    if(!b) return 1;
    ll tmp=1;
    for(ll cur=a;b;b>>=1,cur=cur*cur%m) if(b&1) tmp=tmp*cur%m;
    return tmp;
}
ll inv(ll a,ll m) {return fpow(a,m-2,m);}

#define MottoHayaku ios::sync_with_stdio(false);cin.tie(0);
#define rep(i,n) for(int i=0;i<n;i++)
#define rep1(i,n) for(int i=1;i<=n;i++)
#define F first
#define S second
#define pb push_back
#define uni(c) c.resize(distance(c.begin(),unique(c.begin(),c.end())))
#define unisort(c) sort(c.begin(),c.end()),uni(c)

const int N=1e5+5;
const int C=N*31;

int sz=0,nxt[C][2],mx[C];
void init()
{
    rep(i,sz+1)
    {
        rep(j,2) nxt[i][j]=0;
        mx[i]=0;
    }
    sz=0;
}
void add(int x,int idx)
{
    int cur=0;
    for(int i=29;i>=0;i--)
    {
        int y=(x>>i&1);
        if(nxt[cur][y]==0)
        {
            sz++;
            nxt[cur][y]=sz;
        }
        cur=nxt[cur][y];
        mx[cur]=idx;
    }
}
int qry(int x,int tar)
{
    //dbg(x,tar);
    int cur=0;
    int res=0;
    for(int i=29;i>=0;i--)
    {
        int y=(x>>i&1),z=(tar>>i&1);
        if(z==1)
        {
            if(nxt[cur][y]!=0) res=max(res,mx[nxt[cur][y]]);
            if(nxt[cur][!y]==0) break;
            cur=nxt[cur][!y];
        }
        else
        {
            if(nxt[cur][y]==0) break;
            cur=nxt[cur][y];
        }
    }
    return res;
}

int a[N];

void solve()
{
    ll n,k;
    cin>>n>>k;
    rep1(i,n) cin>>a[i];
    int l=0,r=(1<<30)-1;
    while(l<r)
    {
        int mid=(l+r+1)/2;

        //dbg(mid);
        init();
        ll cnt=0;
        int mx=0;
        rep1(i,n)
        {
            int res=qry(a[i],mid);//res],[i
            //dbg(i,res);
            mx=max(mx,res);
            cnt+=mx;
            add(a[i],i);
        }
        if(cnt>=k) r=mid-1;
        else l=mid;
    }
    cout<<l<<"\n";
}

signed main()
{
    MottoHayaku
    int t;
    cin>>t;
    //t=1;
    while(t--)
    {
        solve();
    }
}