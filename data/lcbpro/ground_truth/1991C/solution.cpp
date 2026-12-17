#include<bits/stdc++.h>

using namespace std;

#define ll long long
#define pb push_back
#define ff first
#define ss second
#define all(s) s.begin(),s.end()
#define rall(s) s.rbegin(),s.rend()

int main(){
    ios_base::sync_with_stdio(false); cin.tie(0); cout.tie(0);
    ll t;
    cin>>t;
    while(t--){
        ll n;
        cin>>n;
        ll a[n+5],c=0;
        for(ll i=1;i<=n;i++){
            cin>>a[i];
            if(a[i]%2==0) c++;
        }
        if(0<c&&c<n){
            cout<<-1<<"\n";
        }    
        else{
            vector<ll>ans;
            if(a[1]%2==1){
                ans.pb(1);
            }
            for(ll i=29;i>=0;i--){
                ans.pb(1ll<<i);
            }
            ans.pb(1);
            cout<<ans.size()<<"\n";
            for(auto x:ans){
                cout<<x<<' ';
            }
            cout<<"\n";
        }
    }
}