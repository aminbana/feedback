#include <bits/stdc++.h>
#define rep(i, a, b) for (int i = a; i <= b; i++)
#define per(i, a, b) for (int i = a; i >= b; i--)
using namespace std;

typedef unsigned long long ull;
typedef pair <int, int> pii;
typedef long long ll;

template <typename T>
inline void read(T &f) {
    f = 0; T fu = 1; char c = getchar();
    while (c < '0' || c > '9') { if (c == '-') { fu = -1; } c = getchar(); }
    while (c >= '0' && c <= '9') { f = (f << 3) + (f << 1) + (c & 15); c = getchar(); }
    f *= fu;
}

template <typename T>
void print(T x) {
    if (x < 0) putchar('-'), x = -x;
    if (x < 10) putchar(x + 48);
    else print(x / 10), putchar(x % 10 + 48);
}

template <typename T>
void print(T x, char t) {
    print(x); putchar(t);
}

const int N = 2e5 + 5, INF = 2e9 + 1;

struct node_t { int l, r, val[2][2]; } p[N << 2];

pair <int, int> seq[N * 2];
int a[N], v[N];
int T, n, mn, len;

void update(int u) {
    rep(a, 0, 1) rep(b, 0, 1) p[u].val[a][b] = INF;
    rep(a, 0, 1) rep(b, 0, 1) rep(c, 0, 1) rep(d, 0, 1) {
        int sum = v[2 * p[u << 1].r + 1 - b] + v[2 * p[u << 1 | 1].l + c];
        if (sum < mn) sum = INF;
        p[u].val[a][d] = min(p[u].val[a][d], max(max(p[u << 1].val[a][b], p[u << 1 | 1].val[c][d]), sum));
    }
}

void build(int u, int l, int r) {
    p[u].l = l; p[u].r = r;
    if (l == r) {
        rep(a, 0, 1) rep(b, 0, 1) p[u].val[a][b] = (a == b ? 0 : INF);
        return;
    }
    int mid = (l + r) >> 1;
    build(u << 1, l, mid);
    build(u << 1 | 1, mid + 1, r);
    update(u);
}

void modify(int u, int x) {
    if (p[u].l == p[u].r) return;
    int mid = (p[u].l + p[u].r) >> 1;
    if (mid >= x) modify(u << 1, x);
    else modify(u << 1 | 1, x);
    update(u);
}

int main() {
    read(T);
    while (T--) {
        read(n);
        for (int i = 1; i <= 2 * n; i++) read(a[i]);
        if (n % 2 == 0) {
            int l = INF, r = 0;
            for (int i = 1; i <= n; i += 2) {
                int x = a[i] + a[i + 1], y = a[i + n] + a[i + n + 1];
                int x2 = a[i] + a[i + n + 1], y2 = a[i + n] + a[i + 1];
                if (x > y) swap(x, y);
                if (x2 > y2) swap(x2, y2);
                l = min(l, max(x, x2));
                r = max(r, min(y, y2));
            }
            print(r - l, '\n');
        } else {
            int now = 1;
            for (int i = 1; i <= n; i++) {
                v[i * 2 - 1] = a[now];
                ++now;
                v[i * 2] = a[now];
                if (now > n) now -= n;
                else now += n;
            }
            v[0] = v[2 * n]; v[2 * n + 1] = v[1];
            len = 0;
            for (int i = 1; i <= n * 2; i += 2) {
                rep(a, 0, 1) rep(b, 0, 1) {
                    int sum = v[i - a] + v[i + 1 + b];
                    seq[++len] = make_pair(sum, i / 2);
                }
            }
            sort(seq + 1, seq + len + 1);
            mn = 0; build(1, 0, n);
            int ans = 2e9;
            for (int i = 1, j; i <= len; i = j + 1) {
                int tmp = min(p[1].val[0][0], p[1].val[1][1]);
                if (tmp == INF) break;
                ans = min(ans, tmp - seq[i].first);
                j = i;
                while (j < len && seq[i].first == seq[j + 1].first) ++j;
                if (j == len) break;
                mn = seq[j + 1].first;
                for (int k = i; k <= j; k++) modify(1, seq[k].second);
            }
            print(ans, '\n');
        }
    }
    return 0;
}