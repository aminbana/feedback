#include <bits/stdc++.h>
#define N 600011
using namespace std;
const int p=998244353;
int t,n,m,f[N],dp[N],a[N],rt;
int fa[N],id[N],sz,lc[N],rc[N],siz[N],dep[N],cl[N][21],cr[N][21],pw[N];
struct BIT
{
	int c[N];
	int query(int x){int ans=0;for(;x;x-=x&-x)ans=max(ans,c[x]);return ans;}
	void add(int x,int p){for(;x<=n;x+=x&-x)c[x]=max(c[x],p);}
	void init(){for(int i=1;i<=n;++i)c[i]=0;}
}tr;
void build(int L,int R,int &x,int d)
{
	if(L==R)
	{
		x=L;
		dep[x]=d;siz[x]=0;
		return;
	}
	if(!x)x=++sz;
	dep[x]=d;
	id[x]=L+R>>1;//printf("id[%d]=%d\n",x,L+R>>1);
	build(L,L+R>>1,lc[x]=0,d+1);build((L+R>>1)+1,R,rc[x]=0,d+1);
	fa[lc[x]]=fa[rc[x]]=x;siz[x]=siz[lc[x]]+siz[rc[x]]+1;
}
void proccl(int x)
{
	// printf(">>>>>>>>proccl(%d)\n",x);
	int ans=1,u=x;
	while(u!=rt)
	{
		cl[x][dep[u]-1]=ans;
		// printf("u:%d\n",u);
		if(u==lc[fa[u]])
		{
			if(id[fa[u]]!=x)ans=1ll*ans*(n-a[x]+1)%p;
			ans=1ll*ans*pw[siz[rc[fa[u]]]]%p;
			// printf("node (%d) subtree pw^%d\n",n-a[x]+1,siz[rc[fa[u]]]);
		}
		u=fa[u];
	}
	cl[x][0]=ans;
}
void proccr(int x)
{
	int ans=1,u=x;
	while(u!=rt)
	{
		cr[x][dep[u]-1]=ans;
		if(u==rc[fa[u]])
		{
			if(id[fa[u]]!=x)ans=1ll*ans*(a[x]-1)%p;
			ans=1ll*ans*pw[siz[lc[fa[u]]]]%p;
		}
		u=fa[u];
	}
	cr[x][0]=ans;
}
struct dat
{
	int a,v1,v2,typ;
	dat(){}
	dat(int _a,int _v1,int _v2,int _typ){a=_a;v1=_v1;v2=_v2;typ=_typ;}
};
vector<dat> vd[N];int pt[N],sum1[N],sum2[N];
void dfs(int u,int L,int R)
{
	if(L==R)
	{
		if(dp[L]==1)f[L]=cr[L][0];
		return;
	}
	int M=L+R>>1;
	dfs(lc[u],L,M);
	// printf("============[%d,%d] u:%d id:%d\n",L,R,u,id[u]);
	for(int i=L;i<=M;++i)if(~a[i])
	{
		vd[dp[i]+1].push_back({a[i],1ll*f[i]*cl[i][dep[u]]%p*a[i]%p,1ll*f[i]*cl[i][dep[u]]%p,id[u]==i});
		pt[dp[i]+1]=vd[dp[i]+1].size()-1;
	}
	for(int i=R;i>M;--i)if(~a[i])
	{
		int x=dp[i];
		while(~pt[x]&&vd[x][pt[x]].a<a[i])
		{
			dat d=vd[x][pt[x]--];
			// printf("i:%d x:%d d:{a:%d,v1:%d,v2:%d,typ:%d}\n",i,x,d.a,d.v1,d.v2,d.typ);
			if(!d.typ)
			{
				sum2[x]=(sum2[x]-d.v1)%p;
				sum1[x]=(sum1[x]+d.v2)%p;
			}
			else
			{
				sum2[x]=(sum2[x]+d.v2)%p;
			}
		}
		f[i]=(f[i]+1ll*sum1[x]*cr[i][dep[u]]%p*a[i]+1ll*sum2[x]*cr[i][dep[u]])%p;
	}
	for(int i=L;i<=M;++i)if(~a[i])
	{
		vd[dp[i]+1].clear();
		pt[dp[i]+1]=-1;
		sum1[dp[i]+1]=sum2[dp[i]+1]=0;
	}
	// printf("fl:");for(int i=L;i<=M;++i)printf("%d ",f[i]);putchar(10);
	// printf("fr:");for(int i=M+1;i<=R;++i)printf("%d ",f[i]);putchar(10);
	dfs(rc[u],M+1,R);
}
int main()
{
	memset(pt,-1,sizeof(pt));
	scanf("%d",&t);while(t--)
	{
		scanf("%d%d",&n,&m);
		pw[0]=1;for(int i=1;i<=n;++i)pw[i]=1ll*pw[i-1]*n%p;
		for(int i=1;i<=n;++i)a[i]=-1;
		for(int i=1;i<=m;++i)
		{
			int x,k;scanf("%d%d",&x,&k);
			if(k==1&&x!=1)k=-1;
			a[x]=k;
		}
		int cnt=0;
		for(int i=1;i<=n;++i)
		{
			cnt+=(a[i]!=-1);
		}
		if(cnt==0)
		{
			printf("%d %d\n",m,pw[n]);
			continue;
		}
		tr.init();
		for(int i=1;i<=n;++i)
		{
			if(!~a[i])dp[i]=-1e9;
			else
			{
				dp[i]=tr.query(a[i]-1)+1;
				tr.add(a[i],dp[i]);
			}
		}
		sz=n;
		rt=0;
		build(1,n,rt,1);
		for(int i=1;i<=n;++i)if(~a[i])proccl(i),proccr(i);
		for(int i=1;i<=n;++i)f[i]=0;
		dfs(rt,1,n);
		// printf("a:");for(int i=1;i<=n;++i)printf("%d ",a[i]);putchar(10);
		// printf("dp:");for(int i=1;i<=n;++i)printf("%d ",dp[i]);putchar(10);
		// printf("f:");for(int i=1;i<=n;++i)printf("%d ",f[i]);putchar(10);
		int ans=0,mx=0;
		for(int i=1;i<=n;++i)mx=max(mx,dp[i]);
		for(int i=1;i<=n;++i)if(dp[i]==mx)
		{
			ans=(ans+1ll*f[i]*cl[i][0]%p*(i!=n?n:1))%p;
		}
		printf("%d %d\n",m-mx,(ans%p+p)%p);
	}
}