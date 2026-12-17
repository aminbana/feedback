#include <bits/stdc++.h>

using namespace std;

const int N = 100'000 + 10;
int n, x;
bool mk[N];

int32_t main() { 
  cin.tie(0)->sync_with_stdio(0);

  int test; cin >> test;
  while (test--) { 
    cin >> n >> x;

    vector<int> value;
    int answer = 1;
    for (int i = 1; i <= n; ++i) { 
      int a; cin >> a;
      if (a > x || x % a != 0) continue;
      vector<int> add;
      if (!mk[a]) add.push_back(a);
      mk[a] = true;
      bool pass = true;
      for (const auto& val : value) { 
        long long ret = 1ll * val * a;
        if (ret > x || x % ret != 0 || mk[ret]) continue;
        mk[ret] = true;
        if (x == ret) pass = false;
        add.push_back(ret);
      }
      
      for (const auto& val : add) value.push_back(val);

      if (!pass) { 
        for (const auto& val : value) mk[val] = false;
        value = {a};
        mk[a] = true;

        answer += 1;
      }
    }
    cout << answer << "\n";

    for (const auto& val : value) mk[val] = false;  
  }
  cerr << 1.0 * clock() / CLOCKS_PER_SEC << "\n";
}