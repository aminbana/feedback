#include <bits/stdc++.h>
using namespace std;

// ecnerwala library
template <typename T> T mod_inv_in_range(T a, T m) {
    // assert(0 <= a && a < m);
    T x = a, y = m;
    T vx = 1, vy = 0;
    while (x) {
        T k = y / x;
        y %= x;
        vy -= k * vx;
        std::swap(x, y);
        std::swap(vx, vy);
    }
    assert(y == 1);
    return vy < 0 ? m + vy : vy;
}

template <typename T> T mod_inv(T a, T m) {
    a %= m;
    a = a < 0 ? a + m : a;
    return mod_inv_in_range(a, m);
}

template <int MOD_> struct modnum {
    static constexpr int MOD = MOD_;
    static_assert(MOD_ > 0, "MOD must be positive");

private:
    int v;

public:

    modnum() : v(0) {}
    modnum(int64_t v_) : v(int(v_ % MOD)) { if (v < 0) v += MOD; }
    explicit operator int() const { return v; }
    friend std::ostream& operator << (std::ostream& out, const modnum& n) { return out << int(n); }
    friend std::istream& operator >> (std::istream& in, modnum& n) { int64_t v_; in >> v_; n = modnum(v_); return in; }

    friend bool operator == (const modnum& a, const modnum& b) { return a.v == b.v; }
    friend bool operator != (const modnum& a, const modnum& b) { return a.v != b.v; }

    modnum inv() const {
        modnum res;
        res.v = mod_inv_in_range(v, MOD);
        return res;
    }
    friend modnum inv(const modnum& m) { return m.inv(); }
    modnum neg() const {
        modnum res;
        res.v = v ? MOD-v : 0;
        return res;
    }
    friend modnum neg(const modnum& m) { return m.neg(); }

    modnum operator- () const {
        return neg();
    }
    modnum operator+ () const {
        return modnum(*this);
    }

    modnum& operator ++ () {
        v ++;
        if (v == MOD) v = 0;
        return *this;
    }
    modnum& operator -- () {
        if (v == 0) v = MOD;
        v --;
        return *this;
    }
    modnum& operator += (const modnum& o) {
        v -= MOD-o.v;
        v = (v < 0) ? v + MOD : v;
        return *this;
    }
    modnum& operator -= (const modnum& o) {
        v -= o.v;
        v = (v < 0) ? v + MOD : v;
        return *this;
    }
    modnum& operator *= (const modnum& o) {
        v = int(int64_t(v) * int64_t(o.v) % MOD);
        return *this;
    }
    modnum& operator /= (const modnum& o) {
        return *this *= o.inv();
    }

    friend modnum operator ++ (modnum& a, int) { modnum r = a; ++a; return r; }
    friend modnum operator -- (modnum& a, int) { modnum r = a; --a; return r; }
    friend modnum operator + (const modnum& a, const modnum& b) { return modnum(a) += b; }
    friend modnum operator - (const modnum& a, const modnum& b) { return modnum(a) -= b; }
    friend modnum operator * (const modnum& a, const modnum& b) { return modnum(a) *= b; }
    friend modnum operator / (const modnum& a, const modnum& b) { return modnum(a) /= b; }
};

template <typename T> T pow(T a, long long b) {
    assert(b >= 0);
    T r = 1; while (b) { if (b & 1) r *= a; b >>= 1; a *= a; } return r;
}

using mint = modnum<998244353>;

void sos(vector<mint>& a, bool rev) {
  for (int z = 1; z < (int)a.size(); z <<= 1) {
    for (int start = z; start < (int)a.size(); start += 2*z) {
      for (int mask = start; mask < start+z; mask++) {
        if (rev) a[mask] -= a[mask^z];
        else a[mask] += a[mask^z];
      }
    }
  }
}

int main () {
  ios_base::sync_with_stdio(0); cin.tie(0);
  int n, m;
  cin >> n >> m;
  // prod[mask] = product of (1-p[i][j]) for i, j in mask
  vector<mint> prod(1<<n, 1);
  vector<int> pc(1<<n);
  for (int i = 1; i < (1<<n); i++) pc[i] = pc[i>>1] + (i&1);
  for (int i = 0; i < m; i++) {
    int u, v;
    mint p, q;
    cin >> u >> v >> p >> q;
    u--, v--;
    prod[(1<<u)|(1<<v)] = 1 - p / q;
  }

  for (int z = 1; z < (1<<n); z <<= 1) {
    for (int start = z; start < (1<<n); start += 2*z) {
      for (int mask = start; mask < start+z; mask++) {
        prod[mask] *= prod[mask^z];
      }
    }
  }

  const int SZ = 1<<(n-1);
  vector<vector<mint>> prod_sos(n+1, vector<mint>(1<<n));
  for (int mask = 0; mask < (1<<n); mask++) {
    prod_sos[n-pc[mask]][(1<<n)-1-mask] = prod[mask];
  }

  for (int c = 0; c <= n; c++) {
    sos(prod_sos[c], 0);
  }
  vector<vector<mint>> res(n-1, vector<mint>(SZ));

  vector<mint> tmp(SZ), dp(SZ);
  dp[0] = 1;
  mint ans = 0;
  auto work = [&] (int cnt) {
    for (int mask = 0; mask < SZ; mask++) {
      if (pc[mask] != cnt) res[cnt][mask] = 0;
      else res[cnt][mask] /= prod[(1<<n)-2*mask-2];
    }
    sos(res[cnt], 1);
    for (int mask = 0; mask < SZ; mask++) {
      dp[mask] += res[cnt][mask];
    }
  };

  for (int cnt = 0; cnt < n-1; cnt++) {
    sos(res[cnt], 1);
    work(cnt);

    fill(tmp.begin(), tmp.end(), 0);
    for (int mask = 0; mask < SZ-1; mask++) {
      if (pc[mask] != cnt) continue;
      mint z = prod[2*mask + 1] * prod[(1<<n)-2*mask-2];
      mint x = dp[mask] * z / (z - prod[(1<<n)-1]);
      ans += x;
      tmp[mask] = x / prod[2*mask+1];
    }

    fill(res[cnt].begin(), res[cnt].end(), 0);
    sos(tmp, 0);
    for (int i = 0; cnt + i < n-1; i++) {
      for (int mask = 0; mask < SZ; mask++) {
        res[cnt+i][mask] += tmp[mask] * prod_sos[i][2*mask+1];
      }
    }

    work(cnt);
  }
  cout << ans << '\n';
}