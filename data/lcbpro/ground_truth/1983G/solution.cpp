// LUOGU_RID: 164514345
#pragma GCC optimize(2)
#pragma GCC optimize(3)
#pragma GCC optimize("Ofast")

#include <bits/stdc++.h>

#define ll long long
#define vc vector
#define pb emplace_back
#define pii pair <int, int>
#define mkp make_pair
#define tup tuple <int, int, int>
#define mkt make_tuple
#define rep(i, a, b) for (int i = (a); i <= (b); i ++)
#define lep(i, a, b) for (int i = (a); i >= (b); i --)

using namespace std;
bool ST;

mt19937 gen(chrono::system_clock::now().time_since_epoch().count());
 

inline int read () {
    int x = 0, w = 0; char ch = getchar (); while (!isdigit (ch)) w |= (ch == '-'), ch = getchar ();
    while (isdigit (ch)) x = x * 10 + (ch ^ 48), ch = getchar (); return w ? - x : x;
}

const int N = 5e5 + 5, LOG = 19;
const int Mod[LOG] = {2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288};

int n, m, mod, len, B, a[N];
ll ans[N];
int DFN, idf[N << 1], type[N << 1];
int sz[N], dep[N], top[N], son[N], fa[N];
vc <int> G[N];
vc <tup> q1[N], q2[N];

inline void dfs1 (int x) {
    sz[x] = 1;
    for (auto y : G[x]) if (y != fa[x]) {
        fa[y] = x; dep[y] = dep[x] + 1; dfs1 (y); sz[x] += sz[y];
        son[x] = sz[y] > sz[son[x]] ? y : son[x];
    }
}

inline void dfs2 (int x, int t) {
    top[x] = t; idf[++ DFN] = x; type[DFN] = 1;
    if (son[x]) dfs2 (son[x], t);
    for (auto y : G[x]) if (y != fa[x] && y != son[x]) dfs2 (y, y);
    idf[++ DFN] = x; type[DFN] = 0;
}

inline int lca (int x, int y) {
    for (; top[x] != top[y]; x = fa[top[x]]) if (dep[top[x]] < dep[top[y]]) swap (x, y);
    return dep[x] < dep[y] ? x : y;
}

struct fenwick {
    int tre[1 << 21], sum;
    #define lb(x) (x & - x)
    inline void add (int p, int v) { ++ p; sum += v; while (p <= Mod[B]) tre[p] += v, p += lb (p); }
    inline int ask (int p) { ++ p; int res = 0; while (p) res += tre[p], p ^= lb (p); return res; }
} t1, t2;

inline int MOD (int x) { x %= Mod[B]; return x < 0 ? x + Mod[B] : x; }

inline void upd (int x, int v) {
    int res = dep[x] % Mod[B];
    int l = ((a[x] >> B) & 1) ? 0 : len;
    
    l = MOD (l + res);
    t1.add (l, v);
    l = MOD (l - 2 * res);
    t2.add (l, v); 
}

int Res[N];

inline void dfs () {
    int x, l, r; len = 1 << B;
    rep (i, 1, DFN) {
        x = idf[i];
        if (type[i] == 1) {
            upd (x, 1);
            for (auto [u, id, v] : q1[x]) {
                r = MOD (u); l = MOD (r - len);
                if (l <= r) Res[id] += v * (t1.ask (r) - t1.ask (l));
                else Res[id] += v * (t1.ask (r) + t1.sum - t1.ask (l));
            }
            for (auto [u, id, v] : q2[x]) {
                r = MOD (u); l = MOD (r - len);
                if (l <= r) Res[id] += v * (t2.ask (r) - t2.ask (l));
                else Res[id] += v * (t2.ask (r) + t2.sum - t2.ask (l));
            }
        }
        else upd (x, - 1);
    }
    rep (i, 1, m) ans[i] += 1ll * len * Res[i], Res[i] = 0;
}

inline void testcase () {
    n = read (); 
    
    rep (i, 0, n) G[i].clear (), q1[i].clear (), q2[i].clear (), son[i] = fa[i] = 0;
    
    for (int i = 1, u, v; i < n; i ++) 
        u = read (), v = read (), G[u].pb (v), G[v].pb (u);
    rep (i, 1, n) a[i] = read ();
    
    DFN = 0; dep[1] = 1; dfs1 (1); dfs2 (1, 1);
    
    m = read ();
    for (int i = 1, s, t, p, len; i <= m; i ++) {
        s = read (); t = read (); ans[i] = 0;
        p = lca (s, t); len = dep[s] + dep[t] - 2 * dep[p];
        q1[s].pb (mkt (dep[s], i, 1));
        if (fa[p]) q1[fa[p]].pb (mkt (dep[s], i, - 1));
        q2[t].pb (mkt (len - dep[t], i, 1));
        q2[p].pb (mkt (len - dep[t], i, - 1));
    }
    
    rep (i, 0, LOG - 1) 
        B = i, dfs ();
    
    rep (i, 1, m) printf ("%lld\n", ans[i]);
}

bool ED;
signed main () {
    int t = read (); while (t --) testcase (); 
    
    return 0;
}