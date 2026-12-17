#include <bits/stdc++.h>
using namespace std;

void chmod(int& x, int k) {
  if (x >= k) x -= k;
  if (x < 0) x += k;
}

int inversemod(int p, int q) {
  // assumes p > 0
  // https://codeforces.com/blog/entry/23365
  return (p > 1 ? q-1LL*inversemod(q%p, p)*q/p : 1);
}

pair<int, int> solve_cong(int a, int b, int m) {
  // solve ax = b mod m
  b %= m;
  if (b < m) b += m;
  int g = __gcd(a, m);
  if (g == 0) g = m;
  if (b % g != 0) {
    return {-1, -1};
  }
  a /= g;
  m /= g;
  b /= g;
  if (a == 0) return {0, 1};
  return {1LL * inversemod(a, m) * b % m, m};
}

pair<int64_t, int64_t> solve_2_cong(int a1, int b1, int m1, int a2, int b2, int m2) {
  auto [r1, n1] = solve_cong(a1, b1, m1);
  auto [r2, n2] = solve_cong(a2, b2, m2);
  if (r1 == -1 || r2 == -1) return {-1, -1};
  int g = __gcd(n1, n2);
  if (r1 % g != r2 % g) return {-1, -1};
  int64_t M = 1LL * n1 * n2 / g;
  // r1 + kn1 = r2 mod n2
  int ng1 = n1/g;
  int ng2 = n2/g;
  int rdiff = (r2 - r1) / g;
  int k = 1LL * inversemod(ng1, ng2) * rdiff % ng2;
  int64_t R = r1 + 1LL * k * n1;
  R %= M;
  if (R < 0) R += M;
  return {R, M};
}

int main () {
  ios_base::sync_with_stdio(0); cin.tie(0);
  int T;
  cin >> T;
  while (T--) {
    int n, w, h;
    int64_t k;
    string s;
    cin >> n >> k >> w >> h >> s;
    int x = 0, y = 0;
    for (char c: s) {
      if (c == 'U') y++;
      if (c == 'D') y--;
      if (c == 'L') x--;
      if (c == 'R') x++;
      chmod(x, 2*w);
      chmod(y, 2*h);
    }

    int64_t ans = 0;
    int fx = x, fy = y;
    x = 0, y = 0;
    for (char c: s) {
      if (c == 'U') y++;
      if (c == 'D') y--;
      if (c == 'L') x--;
      if (c == 'R') x++;
      chmod(x, 2*w);
      chmod(y, 2*h);
      auto [R, M] = solve_2_cong(fx, -x, 2*w, fy, -y, 2*h);
      if (M != -1) {
        // 0 <= i < k
        ans += k/M + (k%M > R);
      }
    }

    cout << ans << '\n';
  }
}