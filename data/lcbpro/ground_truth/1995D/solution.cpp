#include "bits/stdc++.h"

#define rep(i, n) for (int i = 0; i < (n); ++i)
#define rep1(i, n) for (int i = 1; i < (n); ++i)
#define rep1n(i, n) for (int i = 1; i <= (n); ++i)
#define repr(i, n) for (int i = (n) - 1; i >= 0; --i)
#define pb push_back
#define eb emplace_back
#define all(a) (a).begin(), (a).end()
#define rall(a) (a).rbegin(), (a).rend()
#define each(x, a) for (auto &x : a)
#define ar array
#define vec vector
#define range(i, n) rep(i, n)

using namespace std;

using ll = long long;
using ull = unsigned long long;
using ld = double;
using str = string;
using pi = pair<int, int>;
using pl = pair<ll, ll>;

using vi = vector<int>;
using vl = vector<ll>;
using vpl = vector<pl>;
using vpi = vector<pair<int, int>>;
using vvi = vector<vi>;

int Bit(int mask, int b) { return (mask >> b) & 1; }

template<class T>
bool ckmin(T &a, const T &b) {
    if (b < a) {
        a = b;
        return true;
    }
    return false;
}

template<class T>
bool ckmax(T &a, const T &b) {
    if (b > a) {
        a = b;
        return true;
    }
    return false;
}

const int INFi = 2e9;
const int N = 5e5 + 5;
const ll INF = 2e18;

void solve() {
    int n; cin >> n;
    int c, k; cin >> c >> k;
    vector<int> dp(1 << c);
    {
        int mask = 0;
        string s;
        cin >> s;
        vi cnt(c);
        rep(i, k - 1) {
            mask |= 1 << (int) (s[i] - 'A');
            cnt[s[i] - 'A']++;
        }
        for (int r = k - 1; r < n; ++r) {
            mask |= 1 << (int) (s[r] - 'A');
            cnt[s[r] - 'A']++;
            dp[mask] = 1;
            int l = r - k + 1;
            int x = s[l] - 'A';
            cnt[x]--;
            if (!cnt[x]) mask ^= (1 << x);
        }
        dp[1 << (int)(s[n - 1] - 'A')] = 1;
    }
    rep(mask, 1 << c) {
        rep(bit, c) {
            if (mask & (1 << bit)) {
                dp[mask] |= dp[mask ^ (1 << bit)];
            }
        }
    }
    int ans = c;
    rep(mask, 1 << c) {
        int mask2 = mask ^ ((1 << c) - 1);
        if (dp[mask2]) continue;
        ans = min(ans, __builtin_popcount(mask));
    }
    cout << ans << '\n';
}

signed main() {
    ios_base::sync_with_stdio(0);
    cin.tie(0);
    cout.tie(0);
    cout << setprecision(15) << fixed;
    int t = 1;
    cin >> t;
    rep(_, t) {
        solve();
    }

    return 0;
}