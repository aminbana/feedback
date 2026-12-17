#include <bits/stdc++.h>

using namespace std;
#define int long long
mt19937 rnd;
#define app push_back
#define all(x) (x).begin(),(x).end()
#ifdef LOCAL
#define debug(...) [](auto...a){ ((cout << a << ' '), ...) << endl;}(#__VA_ARGS__, ":", __VA_ARGS__)
#define debugv(v) do {cout<< #v <<" : {"; for(int izxc=0;izxc<v.size();++izxc) {cout << v[izxc];if(izxc+1!=v.size()) cout << ","; }cout <<"}"<< endl;} while(0)
#else
#define debug(...)
#define debugv(v)
#endif
#define lob(a,x) lower_bound(all(a),x)
#define upb(a,x) upper_bound(all(a),x)
const int maxn=5e5+5;
vector<int> a[maxn];int p[maxn];int u[maxn][20];vector<int> ch[maxn];int tin[maxn];int tout[maxn];int timer=0;int corn[maxn];
vector<int> b[maxn];
void dfs(int x)
{
    tin[x]=timer;++timer;
    for(int i=1;i<20;++i) {u[x][i]=u[u[x][i-1]][i-1];}
    for(int v:ch[x])
    {
        {
            corn[v]=corn[x]+1;
            u[v][0]=x;
            dfs(v);
        }
    }
    ++timer;tout[x]=timer;
}
bool pred(int x,int y)
{
    return (tin[x]<=tin[y] && tout[x]>=tout[y]);
}
int lca(int x,int y)
{
    if(pred(x,y)) return x;
    for(int i=19;i>=0;--i)
    {
        if(!pred(u[x][i],y))
        {
            x=u[x][i];
        }
    }
    return p[x];
}
int dist(int x,int y)
{
    return corn[x]+corn[y]-2*corn[lca(x,y)];
}
int go(int x,int len)
{
    for(int j=19;j>=0;--j)
    {
        if(len & (1<<j))
        {
            x=u[x][j];
        }
    }
    return x;
}
queue<int> h[maxn];int answ[maxn];
int f(int x)
{
    while(true)
    {
        int o=h[x].front();
        answ[x]=dist(x,o);
        if(b[o].size()<3)
        {
            return answ[x];
        }
        h[x].pop();
        for(int v:b[o])
        {
            if(dist(v,x)>answ[x])
            {
                h[x].push(v);
            }
        }
    }
}
int32_t main()
{
    ios_base::sync_with_stdio(false);cin.tie(0);cout.tie(0);
    int t;cin>>t;
    while(t--)
    {
        int n;cin>>n;
        for(int i=0;i<n;++i) {a[i].clear();ch[i].clear();tin[i]=0;tout[i]=0;timer=0;corn[i]=0;while(!h[i].empty()) h[i].pop(); h[i].push(i);b[i].clear();answ[i]=0;}
        for(int i=1;i<n;++i) {int x;cin>>x;--x;ch[x].app(i);p[i]=x;a[i].app(x);a[x].app(i);}
        dfs(0);
        cout<<1<<' ';
        bool okk=true;
        pair<int,int> diam={0,0};int d=0;
        for(int i=1;i<n;++i)
        {
            if(!okk) {cout<<(-1)<<' ';continue;}
            b[p[i]].app(i);b[i].app(p[i]);
            if(b[i].size()>=4 || b[p[i]].size()>=4) {okk=false;cout<<(-1)<<' ';continue;}
            if(dist(i,diam.first)>d) {++d;diam.second=i;}
            if(dist(i,diam.second)>d) {++d;diam.first=i;}
            auto [x,y]=diam;
            int o=lca(x,y);
            int u1,u2;int len=d/2;
            if(corn[x]-corn[o]>corn[y]-corn[o]) {
                u1=go(x,len);
                if(d%2==1) {u2=go(x,len+1);} else {u2=u1;}
            }
            else if(corn[x]-corn[o]<corn[y]-corn[o]) {
                u1=go(y,len);
                if(d%2==1) {u2=go(y,len+1);} else {u2=u1;}
            }
            else
            {
                u1=o;
                u2=o;
            }
            int ad=(d+1)/2;
            cout<<min(f(u1),f(u2))+ad+1<<' ';
        }
        cout<<'\n';
    }
    return 0;
}
/*
1
6
1 2 3 4 5
*/