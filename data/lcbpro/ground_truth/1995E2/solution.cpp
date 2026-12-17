#include<bits/stdc++.h>
using namespace std;
#define N 205050
struct mat{
	int a[2][2];
	mat(){
		memset(a,0,sizeof a);
	}
	mat operator*(const mat b)const {
		mat c;
		for(int i=0;i<2;i++)for(int j=0;j<2;j++)for(int k=0;k<2;k++)c.a[i][j]|=(a[i][k]&b.a[k][j]);
		return c;
	}
}s[N<<2],zo;
#define lc x<<1
#define rc x<<1|1
int n;
struct node{
	int id,x,y,val;
	bool operator<(const node b)const {
		/*枚举最小值，判断每个最大值是否合法，这里可以双指针，有单调性。最小值更小则最大值只能更小（最优性），这里很妙啊*/
		return val<b.val;
	}
}b[N<<2];
int a[N];
/*用|&矩阵乘法维护二维选择的合法性也很妙啊，矩阵在状态转移图上的本质就是走路*/
void upd(int x,int l,int r,int pos,int p,int q){
	if(l==r){
		s[x].a[p][q]^=1;
		return ;
	}
	int mid=l+r>>1;
	if(pos<=mid)upd(lc,l,mid,pos,p,q);
	else upd(rc,mid+1,r,pos,p,q);
	s[x]=s[lc]*s[rc];
}
bool chk(){//利用走完一圈环后状态相同判断也很妙啊
	return s[1].a[0][0]|s[1].a[1][1];
}
void sol(){
	cin>>n;
	for(int i=1;i<=n<<1;i++)cin>>a[i];
	for(int i=1;i<=n<<2;i++)s[i]=zo;
	if(n%2==0){
		int mn=2e9,mx=0;
		for(int i=1;i<=n;i+=2){
			vector<int>s;s.push_back(a[i]);s.push_back(a[i+n]);s.push_back(a[i+1]);s.push_back(a[i+n+1]);
			mx=max(mx,min(max(s[0]+s[2],s[1]+s[3]),max(s[0]+s[3],s[1]+s[2])));
			mn=min(mn,max(min(s[0]+s[2],s[1]+s[3]),min(s[0]+s[3],s[1]+s[2])));
		}
		cout<<mx-mn<<"\n";return ;
	}
	int m=0;
	for(int i=1;i<=n;i++){
		/*枚举四个状态直接搞*/
		if(i&1){
			b[++m]=(node){i,0,0,a[i]+a[i+1]};
			b[++m]=(node){i,1,0,a[i+n]+a[i+1]};
			b[++m]=(node){i,0,1,a[i]+a[(i==n?1:i+1+n)]};
			b[++m]=(node){i,1,1,a[i+n]+a[(i==n?1:i+1+n)]};
		}
		else {
			b[++m]=(node){i,1,1,a[i]+a[i+1]};//i+n的映射
			b[++m]=(node){i,0,1,a[i+n]+a[i+1]};
			b[++m]=(node){i,1,0,a[i]+a[i+1+n]};
			b[++m]=(node){i,0,0,a[i+n]+a[i+1+n]};
		}
	}
	sort(b+1,b+m+1);
	int p=1,ans=2e9;
	for(int i=1;i<=m;i++){
		while(p<=m&&!chk())upd(1,1,n,b[p].id,b[p].x,b[p].y),++p;
		if(!chk())break;upd(1,1,n,b[i].id,b[i].x,b[i].y);
		ans=min(ans,b[p-1].val-b[i].val);
	}
	cout<<ans<<"\n";
}
signed main(){
	ios::sync_with_stdio(false);cin.tie(0);cout.tie(0);
	int t;cin>>t;while(t--)sol();
	return 0;
}