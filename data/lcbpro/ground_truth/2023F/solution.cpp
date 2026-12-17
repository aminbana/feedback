#include <bits/stdc++.h>

using namespace std;
using ll = long long;

const int N = 300009;

struct node {
    int s, pf, sf, f, len;
    node() { s = len = 0; pf = sf = f = (int)1e9; }
};

node combine(node &a, node &b) {
	node res;
	res.s = a.s + b.s;
	res.len = a.len + b.len;
	res.pf = min(a.pf + b.s, b.pf + 2 * a.len);
	res.sf = min(b.sf + a.s, a.sf + 2 * b.len);
	res.f = min({a.pf + b.sf, 2 * a.len + b.f, 2 * b.len + a.f});
	return res;
}

ll p[N];
node t[N * 4], crr;
int n, q, a[N], lg[N], rg[N], res[N];

void build(int v, int tl, int tr) {
	if (tl == tr) {
		t[v].len = t[v].s = 1;
        t[v].pf = t[v].sf = t[v].f = 2;
		return;
	}

	int tm = (tl + tr) >> 1;
	build(v + v, tl, tm);
	build(v + v + 1, tm + 1, tr);

	t[v] = combine(t[v + v], t[v + v + 1]);
}

void upd(int v, int tl, int tr, int p) {
	if (tl == tr) {
		t[v].s = 3;
		t[v].pf = t[v].sf = t[v].f = 2;
		return;
	}

	int tm = (tl + tr) >> 1;
	if (p <= tm) upd(v + v, tl, tm, p);
	else upd(v + v + 1, tm + 1, tr, p);

	t[v] = combine(t[v + v], t[v + v + 1]);
}

void get(int v, int tl, int tr, int l, int r) {
	if (tr < l || tl > r || l > r) return;

	if (tl >= l && tr <= r) {
		if (crr.len < 1) crr = t[v];
		else crr = combine(crr, t[v]);
		return;
	}

	int tm = (tl + tr) >> 1;
	get(v + v, tl, tm, l, r);
	get(v + v + 1, tm + 1, tr, l, r);
}

int calc(int l, int r) {
    crr = node();
    get(1, 1, n, l, r);
    return min({crr.f, crr.s, crr.pf, crr.sf});
}

void great() {
	for (int i = 1; i <= n; i++) p[i] = p[i - 1] + a[i];

    vector < array < ll , 3 > > e(n + q);
    for (int i = 1; i <= n; i++) e[i] = {p[i], 1, i};
    for (int i = 1; i <= q; i++) e[i + n - 1] = {p[lg[i] - 1], 0, i};

    sort(e.begin(), e.end());

    build(1, 1, n);

	for (auto arr : e) {
		if (arr[1]) upd(1, 1, n, arr[2]);
		else res[arr[2]] = min(res[arr[2]], calc(lg[arr[2]], rg[arr[2]] - 1));
	}
}

void solve() {
    cin >> n >> q;

    for (int i = 1; i <= n; i++) cin >> a[i];

    for (int i = 1; i <= q; i++) cin >> lg[i] >> rg[i];

    for (int i = 1; i <= q; i++) res[i] = (int)1e9;

    great();

    reverse(a + 1, a + n + 1);

	for (int i = 1; i <= q; i++) {
		lg[i] = n - lg[i] + 1;
		rg[i] = n - rg[i] + 1;
		swap(lg[i], rg[i]);
	}

	great();

	for (int i = 1; i <= q; i++) {
		if (p[rg[i]] - p[lg[i] - 1] < 0) cout << "-1\n";
		else if (lg[i] == rg[i]) cout << "0\n";
		else cout << res[i] << "\n";
	}
}

int main() {
    ios_base::sync_with_stdio(0); cin.tie(0);

    int t;
    cin >> t;

    while (t--) solve();
}