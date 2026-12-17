#include<bits/stdc++.h>
using namespace std;
typedef long long lg;
typedef long double ld;
#define INF 500'000'000'000'000'000
#define ff first
#define ss second
#define pii pair<lg,lg>

lg n,m,k,t;
string s;
lg arr[200005];
lg arr2[200005];

int main(){
    ios_base::sync_with_stdio(0);
    cin.tie(0);
    cin >> t;
    while(t--){
        cin >>n;
        for(lg i=1;i<=n;i++){
            cin >> arr[i];
        }

        lg tt = 2;
        lg sum = 0;
        while(tt--){
            //2번하기
            for(lg i=1;i<=n;i++){
                sum += arr[i];
            }

            map<lg,lg> M;
            //2번을 어떻게 구함
            lg cur = 0;
            for(lg i=1;i<=n;i++){
                M[arr[i]]++;
                if(M[arr[i]] >= 2){
                    cur= max(cur, arr[i]);
                }
                arr2[i] = cur;
            }
            for(lg i=1;i<=n;i++){
                arr[i] = arr2[i];
            }
        }
        for(lg i=n,j=1;i>=1;i--,j++){
            sum += arr[i] * j;            
        }

        cout << sum <<"\n";
    }
}