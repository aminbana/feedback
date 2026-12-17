#include<set>
#include<map>
#include<ctime>
#include<queue>
#include<stack>
#include<cmath>
#include<vector>
#include<cstdio>
#include<cstdlib>
#include<cstring>
#include<iostream>
#include<algorithm>

#define int long long

using namespace std;

const int N = 1e6 + 100;
const int MOD = 998244353;
const int INF = 1e18 + 7;

int gi()
{
   int s=0,f=1;char ch=getchar();
   while(!(ch>='0'&&ch<='9')) f=(ch=='-'?-1:1),ch=getchar();
   while(ch>='0'&&ch<='9') s=s*10+ch-'0',ch=getchar();
   return s*f;
}

int PRINT[333];
void print(int x)
{
    if(!x) 
    {
        putchar('0');
        return;
    }
    if(x<0) putchar('-'),x=-x;
    int ppp=0;
    while(x) PRINT[++ppp]=x%10,x/=10;
    for(int i=ppp;i>=1;--i) putchar(PRINT[i]+'0');
}

int T;
int n,m,q;
int A[N],B[N],C[N],S[N];
int f[N][2];// 1: get it

map<int,int>vis;

bool check(int x)
{
    for(int i=1;i<=n;++i)
    {
        if(A[i]>=x) C[i]=1;
        else C[i]=-1;
        S[i]=S[i-1]+C[i];
    }
    int Max=-1;
    for(int i=1;i<=n;++i)
    {
        int t=i%m;
        if(t==1)
        {
            Max=max(Max,C[i]);
            f[i][1]=C[i],f[i][0]=Max;
        }
        else
        {
            f[i][1]=max(f[i-1][0],f[i-1][1])+C[i];
            if(i>m) f[i][0]=max(f[i-m][1],f[i-m][0]);
            else f[i][0]=-INF;
        }
    }
    if(f[n][0]>0||f[n][1]>0) return 1;
    return 0;
}

signed main()
{
    T=gi();
    while(T--)
    {
        n=gi(),m=gi();
        
        q=n%m;
        for(int i=1;i<=n;++i) A[i]=B[i]=gi();
        sort(B+1,B+1+n);
        if(m==1)
        {
        	printf("%lld\n",B[n]);
        	continue;
		}
        int l=1,r=n,res=0,mid;
        while(l<=r)
        {
            mid=(l+r)>>1;
            if(check(B[mid])) l=mid+1,res=mid;
            else r=mid-1;
        }
        printf("%lld\n",B[res]);
    }
}