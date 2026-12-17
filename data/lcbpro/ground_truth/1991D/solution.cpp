#include <bits/stdc++.h>
typedef long long ll;

using namespace std;

void solve() {
    int n;
    cin >> n;
    if(n <= 5) {
        cout << (n + 2) / 2 << '\n';
        for(int i = 1; i <= n; i++) {
            cout << (i + 2) / 2 << ' ';
        }
        cout << '\n';
    }
    else {
        cout << "4\n";
        for(int i = 1; i <= n; i++) {
            cout << (i % 4) + 1 << ' ';
        }
        cout << '\n';
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(0);
    int tc_count;
    cin >> tc_count;
    while(tc_count--) {
        solve();
    }
}