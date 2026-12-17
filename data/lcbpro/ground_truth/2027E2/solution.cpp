#include<iostream>
#include<cstdio>
#include<fstream>
#include<cstring>
#include<queue>
#include<cassert>
#define fopen(x, y) freopen(x".in", "r", stdin); freopen(y".out", "w", stdout);
#define int long long
#ifdef int
#define inf 0x3f3f3f3f3f3f3f3fll
#else
#define inf 0x3f3f3f3f
#endif

const int mod = 1000000007;

using namespace std;

int f[45][45][3][7][2];  //第 i 位，popcount=j, 012 与 a 大小关系<=>，与 a 匹配位数 <=1 or >=2，<b or =b 

int n, a[10005], b[10005], vis[45];

int u[45], v[45], w[45];

inline int highbit(int x) {
	if(x == 0) return 0;
	int res = 1;
	while((res << 1) <= x) res <<= 1;
	return res;
}
inline int lowbit(int x) {
	return x & -x;
}

inline int hb2(int x) {
	return highbit(x ^ highbit(x));
}

struct node {
	int a, b, c, d, e;
};

void calc(int a, int b) {
	if(highbit(b) > highbit(a)) {
		int q = highbit(a) << 1;
		calc(a, q - 1);
		int mul = b / q;
		for(int i = 0; i < 32; i++) v[i] *= mul, v[i] %= mod;
		calc(a, b & (q - 1));
		return ;
	}
	memset(f, 0, sizeof(f));
	int hb = __builtin_ctz(highbit(a));
	if(highbit(b) < highbit(a)) f[hb][0][0][0][1] = 1;
	else f[hb][1][1][1][1] = f[hb][0][0][1][0] = 1;
	queue<node> q; 
	q.push({hb, 0, 0, 0, 1}), q.push({hb, 1, 1, 1, 1}), q.push({hb, 0, 0, 1, 0});
	int hb2a = hb2(a);
	for(int i = hb; i > 0; i--) {
		int atb = (a >> (i - 1)) & 1, btb = (b >> (i - 1)) & 1;
		int mxj = hb - i + 1;
//		for(int j = 0; j <= mxj; j++) {
//			for(int ca = 0; ca < 3; ca++) {
//				for(int ea = 0; ea < 7; ea++) {
//					for(int eb = 0; eb < 2; eb++) {
		while(!q.empty() && q.front().a == i) {
			node r = q.front(); q.pop();
			int j = r.b, ca = r.c, ea = r.d, eb = r.e;
			if(!f[i][j][ca][ea][eb]) continue;
						for(int tb = 0; tb < 2; tb++) {
							if(!btb && tb && eb) continue;
							int can = ca;
							if(ca == 1 && tb != atb) {
								if(tb < atb) can = 0;
								if(tb > atb) can = 2;
							}
							int ean = ea, ebn = eb;
							int in = i - 1, jn = j + tb;
							if(ca == 1 && tb == atb && tb == 1 && ean <= 2) {
								ean++;
								if(ean > 2) ean = 2;
							}
							else if(ca == 1 && tb > atb && ean <= 2) {
								if(ean <= 1) {
									ean = 3;
								}
								else {
									ean = 5;
								}
							}
							else if(ean == 5 && tb) ean = 6; 
							if(tb && ean == 3 && (1 << (i - 1)) <= hb2a) {
								ean = 4;
							}
							if(tb < btb) ebn = 0;
							q.push({in, jn, can, ean, ebn});
							f[in][jn][can][ean][ebn] += f[i][j][ca][ea][eb];
						}
						f[i][j][ca][ea][eb] = 0;
//					}
//				}
//			}
//		}
		} // while q
	}
	for(int j = 0; j <= hb + 1; j++) {
		for(int ca = 0; ca < 3; ca++) {
			for(int ea = 0; ea < 7; ea++) {
				for(int eb = 0; eb < 2; eb++) {
					int sg = 114514;
					if(ca <= 1) {
						sg = j;
					}
					else {
						if(ea == 5) {
							sg = 0;
						}
						else if(ea == 6 || ea == 4) sg = j;
						else if(ea == 3) sg = (j - 1) ^ 1;
					}
					if(sg != 114514) {
						v[sg] += f[0][j][ca][ea][eb];
//						if(f[0][j][ca][ea][eb]) {
//							cout << j << ' ' << ca << ' ' << ea << ' ' << eb << '#';
//							cout << f[0][j][ca][ea][eb] << ' ' << sg;
//							cout << '\n';
//						}
					}
				}
			} 
		} 
	}
	for(int i = 0; i < 32; i++) {
		v[i] %= mod;
	}
}

void work() {
	cin >> n;
	int xum = 0;
	for(int i = 1; i <= n; i++) {
		cin >> a[i];
	}
	memset(u, 0, sizeof(u));
	u[0] = 1;
	for(int i = 1; i <= n; i++) {
		cin >> b[i];
		memset(v, 0, sizeof(v));
		memset(w, 0, sizeof(v));
		calc(a[i], b[i]);
		v[0]--;
		for(int j = 0; j < 32; j++) for(int k = 0; k < 32; k++) {
			w[j ^ k] = (w[j ^ k] + u[j] * v[k]) % mod;
		}
		for(int j = 0; j < 32; j++) u[j] = w[j];
//		for(int j = 0; j < 32; j++) {
//			cout << v[j] << ' ';
//		}cout << '\n';
	}
	cout << u[0] << '\n';
//	int i, j, ca, ea, eb;
//	cin >> i >> j >> ca >> ea >> eb;
//	while(i != -1) {
//		cout << f[i][j][ca][ea][eb] << endl;
//		cin >> i >> j >> ca >> ea >> eb;
//	}
//	cout << ((xum == 0) ? "Bob\n" : "Alice\n");
}

signed main() {
	ios::sync_with_stdio(false); cin.tie(0);
	int _ = 1;
	cin >> _;
	while(_--) work();
}