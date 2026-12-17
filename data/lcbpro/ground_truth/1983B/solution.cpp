#include <algorithm>
#include <bitset>
#include <cassert>
#include <chrono>
#include <cmath>
#include <deque>
#include <iomanip>
#include <iostream>
#include <map>
#include <queue>
#include <random>
#include <set>
#include <string>
#include <vector>
typedef long long ll;
typedef long double ld;
using namespace std;

int main()
{
    ios::sync_with_stdio(false);
    cin.tie(0);
    int t;
    cin >> t;
    while (t--)
    {
        int n, m;
        cin >> n >> m;
        vector<int> r(n), c(m);
        for (int i = 0; i < n; i++)
        {
            string s;
            cin >> s;
            for (int j = 0; j < m; j++) r[i] += (int)(s[j] - '0'), c[j] += (int)(s[j] - '0');
        }
        for (int i = 0; i < n; i++)
        {
            string s;
            cin >> s;
            for (int j = 0; j < m; j++) r[i] -= (int)(s[j] - '0'), c[j] -= (int)(s[j] - '0');
        }
        bool okay = true;
        for (int i = 0; i < n; i++) if (r[i] % 3 != 0) okay = false;
        for (int i = 0; i < m; i++) if (c[i] % 3 != 0) okay = false;
        cout << (okay ? "YES\n" : "NO\n");
    }
    return 0;
}