#include <bits/stdc++.h>

using namespace std;

const int c=300005;

long long n, t[c], opt[c], spec[c], dif[c];
vector<int> sz[c];
bool v[c];
void dfs(int a) {
    v[a]=true;
    int si=sz[a].size();
    long long sum=0;
    vector<long long> add(si+2, 0);
    for (int i=1; i<=si+1; i++) {
        add[i]=t[a]*i;
    }

    for (auto x:sz[a]) {
        if (!v[x]) {
            dfs(x);
        }
        sum+=opt[x];
        if (spec[x]<=si+1) add[spec[x]]+=dif[x];
    }

    int minpos=1, minpos2;
    for (int i=2; i<=si+1; i++) {
        if (add[i]<add[minpos]) {
            minpos=i;
        }
    }
    opt[a]=sum+add[minpos];
    spec[a]=minpos;
    minpos2=(minpos==1 ? 2 : 1);
    for (int i=1; i<=si+1; i++) {
        if (add[i]<add[minpos2] && i!=minpos) {
            minpos2=i;
        }
    }
    dif[a]=add[minpos2]-add[minpos];
}
void solve() {
    cin >> n;
    for (int i=1; i<=n; i++) {
        cin >> t[i];
    }
    for (int i=1; i<n; i++) {
        int a, b;
        cin >> a >> b;
        sz[a].push_back(b), sz[b].push_back(a);
    }

    //cout << "valasz........ ";
    if (n==1) {
        cout << t[1] << "\n";
    } else {
        dfs(1);
        cout << opt[1] << "\n";
    }

    for (int i=0; i<=n; i++) {
        opt[i]=0, spec[i]=0, dif[i]=0, v[i]=0;
        sz[i].clear();
    }
    // nullazas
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
5
47 15 32 29 23
1 2
1 3
2 4
2 5
*/