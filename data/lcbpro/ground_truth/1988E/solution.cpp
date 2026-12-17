#include <bits/stdc++.h>

using namespace std;

using ll = long long;
using ull = unsigned long long;
using ld = long double;

#define pbc push_back
#define pob pop_back()
#define mp make_pair
#define all(a) (a).begin(), (a).end()
#define vin(a)        \
    for (auto& i : a) \
    cin >> i

// mt19937 rnd(chrono::steady_clock::now().time_since_epoch().count());

template <typename T1, typename T2>
inline void chkmin(T1& x, const T2& y) {
    if (y < x)
        x = y;
}

template <typename T1, typename T2>
inline void chkmax(T1& x, const T2& y) {
    if (x < y)
        x = y;
}

struct SegmentTreeLeft{
    int n;
    vector<int> tree;
    SegmentTreeLeft() = default;
    void build(int v, int tl, int tr, const vector<int>& a) {
        if (tl >= tr) return;
        if (tl == tr - 1) {
            tree[v] = a[tl];
        } else {
            int tm = (tl + tr) / 2;
            build(v * 2, tl, tm, a);
            build(v * 2 + 1, tm, tr, a);
            tree[v] = min(tree[v * 2], tree[v * 2 + 1]);
        }
    } 
    SegmentTreeLeft(const vector<int>& a) : n(a.size()), tree(4 * n, INT_MAX) {
        build(1, 0, n, a);
    }
    int findLeftLess(int v, int tl, int tr, int l, int r, int val) {
        if (tl >= r || tr <= l) return -1;
        if (tree[v] >= val) return -1;
        if (tl == tr - 1) {
            return tl;
        }
        int tm = (tl + tr) / 2;
        int ans = findLeftLess(v * 2 + 1, tm, tr, l, r, val);
        if (ans != -1) {
            return ans;
        }
        ans = findLeftLess(v * 2, tl, tm, l, r, val);
        return ans;
    }
    int findLeftLess(int val, int r) {
        // for (int i = r; i >= 0; --i) {
        //     if (tree[i] < val) {
        //         return i;
        //     }
        // }
        // return -1;
        return findLeftLess(1, 0, n, 0, r + 1, val);
    }
};

struct SegmentTreeRight{
    int n;
    SegmentTreeLeft st;
    SegmentTreeRight() = default;
    SegmentTreeRight(vector<int> a) : n(a.size()) {
        reverse(all(a));
        st = SegmentTreeLeft(a);
    }
    int findRightLess(int val, int l) {
        int fans = st.findLeftLess(val, n - 1 - l);
        return n - 1 - fans;
    }
};


void solve() {
    int n;
    cin >> n;
    vector<int> a(n);
    vin(a);
    vector<ll> ans(n);
    
    auto addAns = [&] (int l, int r, ll val) {
        chkmax(l, 0);
        chkmin(r, n - 1);
        if (l > r) return;
        // for (int i = l; i <= r; ++i) {
        //     ans[i] += val;
        // }
        ans[l] += val;
        if (r + 1 < n) {
            ans[r + 1] -= val;
        }
    };

    auto stl = SegmentTreeLeft(a);
    auto str = SegmentTreeRight(a);

    for (int i = 0; i < n; ++i) {
        int L = stl.findLeftLess(a[i], i);
        int R = str.findRightLess(a[i], i);
        addAns(0, L - 1, (ll)(i - L) * (R - i) * a[i]);
        addAns(R + 1, n - 1, (ll)(i - L) * (R - i) * a[i]);
        addAns(L + 1, i - 1, (ll)(i - L - 1) * (R - i) * a[i]);
        addAns(i + 1, R - 1, (ll)(i - L) * (R - i - 1) * a[i]);
        int LL = stl.findLeftLess(a[i], L - 1);
        addAns(L, L, (ll)(i - LL - 1) * (R - i) * a[i]);
        int RR = str.findRightLess(a[i], R + 1);
        addAns(R, R, (ll)(i - L) * (RR - i - 1) * a[i]);
    }

    for (int i = 1; i < n; ++i) {
        ans[i] += ans[i - 1];
    }

    for (int i = 0; i < n; ++i) {
        if (i > 0) {
            cout << " ";
        }
        cout << ans[i];
    }
    cout << "\n";
}

signed main() {
    ios_base::sync_with_stdio(0), cin.tie(0), cout.tie(0);
    cout.precision(20), cout.setf(ios::fixed);
    int t;
    cin >> t;
    while (t--) {
        solve();
    }
    return 0;
}