//这回只花了114514min就打完了。
//真好。记得多手造几组。ACM拍什么拍。 
#include "bits/stdc++.h"
using namespace std;
using ui=unsigned; using db=long double; using ll=long long; using ull=unsigned long long; using lll=__int128;
template<class T1, class T2> istream &operator>>(istream &cin, pair<T1, T2> &a) { return cin>>a.first>>a.second; }
template<class T1> istream &operator>>(istream &cin, vector<T1> &a) { for (auto &x:a) cin>>x; return cin; }
template<class T1> istream &operator>>(istream &cin, valarray<T1> &a) { for (auto &x:a) cin>>x; return cin; }
template<class T1, class T2> bool cmin(T1 &x, const T2 &y) { if (y<x) { x=y; return 1; } return 0; }
template<class T1, class T2> bool cmax(T1 &x, const T2 &y) { if (x<y) { x=y; return 1; } return 0; }
template<class T1> vector<T1> range(T1 l, T1 r, T1 step=1) { assert(step>0); int n=(r-l+step-1)/step, i; vector<T1> res(n); for (i=0; i<n; i++) res[i]=l+step*i; return res; }
template<class T1> basic_string<T1> operator*(const basic_string<T1> &s, int m) { auto r=s; m*=s.size(); r.resize(m); for (int i=s.size(); i<m; i++) r[i]=r[i-s.size()]; return r; }
istream &operator>>(istream &cin, lll &x) { x=0; static string s; cin>>s; for (char c:s) x=x*10+(c-'0'); return cin; }
ostream &operator<<(ostream &cout, lll x) { static char s[60]; int tp=1; s[0]='0'+(x%10); while (x/=10) s[tp++]='0'+(x%10); while (tp--) cout<<s[tp]; return cout; }
#if !defined(ONLINE_JUDGE)&&defined(LOCAL)
#include "my_header\debug.h"
#else
#define dbg(...) ;
#endif
template<class T1, class T2> ostream &operator<<(ostream &cout, const pair<T1, T2> &a) { return cout<<a.first<<' '<<a.second; }
template<class T1, class T2> ostream &operator<<(ostream &cout, const vector<pair<T1, T2>> &a) { for (auto &x:a) cout<<x<<'\n'; return cout; }
template<class T1> ostream &operator<<(ostream &cout, vector<T1> a) { int n=a.size(); if (!n) return cout; cout<<a[0]; for (int i=1; i<n; i++) cout<<' '<<a[i]; return cout; }
template<class T1> ostream &operator<<(ostream &cout, const valarray<T1> &a) { int n=a.size(); if (!n) return cout; cout<<a[0]; for (int i=1; i<n; i++) cout<<' '<<a[i]; return cout; }
template<class T1> ostream &operator<<(ostream &cout, const vector<valarray<T1>> &a) { int n=a.size(); if (!n) return cout; cout<<a[0]; for (int i=1; i<n; i++) cout<<'\n'<<a[i]; return cout; }
template<class T1> ostream &operator<<(ostream &cout, const vector<vector<T1>> &a) { int n=a.size(); if (!n) return cout; cout<<a[0]; for (int i=1; i<n; i++) cout<<'\n'<<a[i]; return cout; }
#define all(x) (x).begin(),(x).end()
#define print(...) cout<<format(__VA_ARGS__)
#define println(...) cout<<format(__VA_ARGS__)<<'\n'
#define err(...) cerr<<format(__VA_ARGS__)
#define errln(...) cerr<<format(__VA_ARGS__)<<'\n'
mt19937 rnd(245);
int main()
{
	ios::sync_with_stdio(0); cin.tie(0);
	cout<<fixed<<setprecision(15);
	int T; cin>>T;
	while (T--)
	{
		int n, m, i, j, k, q;
		cin>>n>>m>>k>>q;
		// n=rnd()%100+1, m=rnd()%100+1;
		// k=rnd()%min(n, m)+1; q=1000;
		string ops(q, 'H');
		// for (char &c:ops) if (rnd()&1) c='V';
		// dbg(n, m, k, ops);
		cin>>ops;
		vector a(n+1, vector<int>(m+1));

		auto op=[&](int x, int y, char c)
			{
				cout<<x<<' '<<y<<'\n';
				// cout<<
				// dbg(x, y, c);
				if (c=='H')
				{
					for (int i=0; i<k; i++)
					{
						assert(!a[x][y+i]);
						a[x][y+i]=1;
					}
				}
				else
				{
					for (int i=0; i<k; i++)
					{
						assert(!a[x+i][y]);
						a[x+i][y]=1;
					}
				}
				vector<int> col(m+1, 1), row(n+1, 1);
				for (int i=1; i<=n; i++)
				{
					int tot=0;
					for (int j=1; j<=m; j++) tot+=a[i][j];
					if (tot==m) row[i]=0;
				}
				for (int i=1; i<=m; i++)
				{
					int tot=0;
					for (int j=1; j<=n; j++) tot+=a[j][i];
					if (tot==n) col[i]=0;
				}
				// for (int i=1; i<=n; i++) for (int j=1; j<=m; j++) cerr<<a[i][j]<<" \n"[j==m];
				// cerr<<endl;
				for (int i=1; i<=n; i++) for (int j=1; j<=m; j++) a[i][j]&=row[i]&col[j];
				// for (int i=1; i<=n; i++) for (int j=1; j<=m; j++) cerr<<a[i][j]<<" \n"[j==m];
				// cerr<<"------------------------------------------\n";
			};
		for (char c:ops)
		{
			if (c=='H')
			{
				for (i=k+1; i<=n; i++)
				{
					int tot=0;
					for (j=1; j<=k; j++) tot+=a[i][j];
					if (tot==0)
					{
						op(i, 1, 'H');
						break;
					}
				}
				if (i>n)
				{
					for (i=k; i; i--)
					{
						int tot=0;
						for (j=k+1; j<=m; j++) tot+=a[i][j];
						if (tot==m-k)
						{
							op(i, 1, 'H');
							break;
						}
					}
					if (i==0)
					{
						for (i=k; i; i--)
						{
							int tot=0;
							for (j=1; j<=k; j++) tot+=a[i][j];
							if (tot==0)
							{
								op(i, 1, 'H');
								break;
							}
						}
						assert(i);
					}
				}
			}
			else
			{
				for (i=k+1; i<=m; i++)
				{
					int tot=0;
					for (j=1; j<=k; j++) tot+=a[j][i];
					if (tot==0)
					{
						op(1, i, 'V');
						break;
					}
				}
				if (i>m)
				{
					for (i=k; i; i--)
					{
						int tot=0;
						for (j=k+1; j<=n; j++) tot+=a[j][i];
						if (tot==n-k)
						{
							op(1, i, 'V');
							break;
						}
					}
					if (i==0)
					{
						for (i=k; i; i--)
						{
							int tot=0;
							for (j=1; j<=k; j++) tot+=a[j][i];
							if (tot==0)
							{
								op(1, i, 'V');
								break;
							}
						}
						assert(i);
					}
				}
			}
		}
	}
}