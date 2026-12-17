#include <bits/stdc++.h>
using namespace std;
#define ll long long 


int main() {
	ll p = 1000000007;
	int t = 0;
    cin >> t;
    while(t--){
        ll n, m, k;
        cin >> n >> m >> k;

        vector <ll> ans;

        for(int i = n; i >= k; i--)     ans.push_back(i);
        for(int i = m + 1; i < k; i++)  ans.push_back(i);
        for(int i = 1; i <= m; i++)     ans.push_back(i);

        for(int i = 0; i < n; i++)  cout << ans[i] << " ";
        cout << endl;
    }
	return 0;
}