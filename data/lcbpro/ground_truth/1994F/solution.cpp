//为何在梦里还要为现实辩护？ 
#include<bits/stdc++.h>
using namespace std;
const int maxn=1000005;
int n,m,T,flg;
int deg[maxn],xx[maxn],yy[maxn],cc[maxn],vis[maxn],evis[maxn];
vector<int>g[maxn],h[maxn];
vector<int>ans;
int dfs(int x,int last,int laste){
	int now=deg[x]&1;
	vis[x]=1;
	for(int i=0;i<g[x].size();i++){
		int k=g[x][i],y=xx[k]+yy[k]-x;
		if(vis[y]==0)
			now^=dfs(y,x,k);
	}
	if(now&&laste)
		h[x].emplace_back(laste),h[last].emplace_back(laste);
	return now;
}
void solve(int x){
	while(!h[x].empty()){
		int k=h[x].back(),y=xx[k]+yy[k]-x;
		h[x].pop_back();
		if(evis[k])
			continue;
		evis[k]=1,solve(y);
		ans.emplace_back(x);
	}
}
int main(){
	scanf("%d",&T);
	while(T--){
		ans.clear(),flg=0;
		scanf("%d%d",&n,&m);
		for(int i=1;i<=m;i++){
			scanf("%d%d%d",&xx[i],&yy[i],&cc[i]);
			if(cc[i])
				deg[xx[i]]++,deg[yy[i]]++,h[xx[i]].emplace_back(i),h[yy[i]].emplace_back(i);
			else g[xx[i]].emplace_back(i),g[yy[i]].emplace_back(i);
		}
		for(int i=1;i<=n&&flg==0;i++)
			if(vis[i]==0)
				flg|=dfs(i,0,0);
		if(flg)
			puts("NO");
		else{
			puts("YES");
			ans.emplace_back(1),solve(1);
			printf("%d\n",ans.size()-1);
			for(int i=0;i<ans.size();i++)
				printf("%d ",ans[i]);
			puts("");
		}
		for(int i=1;i<=n;i++)
			vis[i]=deg[i]=0,g[i].clear(),h[i].clear();
		for(int i=1;i<=m;i++)
			evis[i]=0;
	}
	return 0;
}