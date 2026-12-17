/**
 *    author:  tourist
 *    created: 15.07.2024 23:31:08
**/
#include <bits/stdc++.h>

using namespace std;

#ifdef LOCAL
#include "algo/debug.h"
#else
#define debug(...) 42
#endif

int main() {
  ios::sync_with_stdio(false);
  cin.tie(0);
  int tt;
  cin >> tt;
  while (tt--) {
    int n, k;
    cin >> n >> k;
    cout << (n - 1 + k - 2) / (k - 1) << '\n';
  }
  return 0;
}