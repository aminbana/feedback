#include <bits/stdc++.h>

using namespace std;

void solve() {
    int cnt, n, ans=0;
    cin >> cnt;
    while (cnt--) {
        cin >> n;
        int x;
        for (int i=1; i<n; i++) cin >> x;
        while (n>=0) {
            int add=n-(n & ans);
            ans+=add, n-=add;
            n--;
        }
    }

    cout << ans << "\n";
}
int main()
{
    ios_base::sync_with_stdio(false);
    int w;
    cin >> w;
    while (w--) {
        solve();
    }
    return 0;
}
/*
1
4 2
1 1 1 1
*/