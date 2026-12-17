#include <bits/stdc++.h>
using namespace std;
#ifdef LOCAL
void print() {cerr << ']' << endl;}
template<typename Head, typename... Tail> void print(Head H, Tail... T) {cerr << ' ' << H; if(sizeof...(T)) cerr << ','; print(T...); }
template<typename T> ostream& operator << (ostream& os, vector<T> v){os << "["; bool first = 1; for(auto x : v) {if(!first) os << ", "; os << x; first = 0;} os << "]"; return os;}
template<typename A, typename B> ostream& operator <<(ostream& os,pair<A, B> p) {return os << "(" << p.first << ", " << p.second << ")"; return os;}
template<typename A, typename B, typename C> ostream& operator << (ostream& os, tuple<A, B, C> a) {os << '(' << get<0>(a) << ", " << get<1>(a) << ", " << get<2>(a) << ")"; return os;}
template<typename A, size_t S> ostream& operator << (ostream& os, array<A, S> a) {os << "["; bool first = 1; for(auto x : a) {if(!first) os << ", "; os << x; first = 0;} os << "]"; return os;}
template<typename A> ostream& operator << (ostream& os, set<A> s) {os << "["; bool first = 1; for(auto x : s) {if(!first) os << ", "; os << x; first = 0;} os << "]"; return os;}
template<typename A, typename B> ostream& operator << (ostream& os, map<A, B> m) {os << "["; bool first = 1; for(auto x : m) {if(!first) os << ", "; os << x; first = 0;} os << "]"; return os;}
#define dbg(...) cerr << '[' << #__VA_ARGS__ << ":", print(__VA_ARGS__);
#else
#define dbg(...)
#endif // LOCAL

#define pb push_back
#define vt vector
#define ar array
#define ll long long
#define sz(x) int((x).size())
#define all(x) (x).begin(),(x).end()
#define rall(x) (x).rbegin(),(x).rend()

template<typename U> using pq = priority_queue<U>;
template<typename U> using pqg = priority_queue<U, vt<U>, greater<U>>;

template<typename T> istream& operator>>(istream& is,  vector<T> &v){for (auto& x : v) is >> x; return is;}

template<typename T, typename U> bool umax(T& a, U b) {return  a < b ? a = b, 1 : 0;}
template<typename T, typename U> bool umin(T& a, U b) {return  a > b ? a = b, 1 : 0;}

mt19937 rng(chrono::steady_clock::now().time_since_epoch().count());
#define uid(a, b) uniform_int_distribution<int>(a, b)(rng)



const int INF = 1e9 +5;
const ll LLINF = (ll)1e18 +5;
const int MOD = 1e9 + 7;

const char nl = '\n';

int i4[4] = {1,0,-1,0};
int j4[4] = {0,1,0,-1};



void solve()
{
    int N;
    cin >> N;
    string s;
    cin >> s;
    vt<pair<int, int>> segs;
    for(char c : s)
    {
        if(segs.empty() || segs.back().first != c) segs.emplace_back(c, 1);
        else segs.back().second++;
    }
    int cnt = 0;
    for(auto& [a, b] : segs)
    {
        if(a == '1') cnt += b;
        else --cnt;
    }

    cout << (cnt > 0 ? "YES" : "NO") << nl;

}


int main() {
    ios::sync_with_stdio(false);
    cin.tie(0);

    clock_t myClock = clock();
    int tt = 1;
    cin >> tt;
    for(int i = 1; i <= tt;i++)
    {
        //cout << "Case #" << i << ": ";
        solve();
    }
    #ifdef LOCAL
    myClock = clock() - myClock;
    printf ("Running time was %ld clicks (%f seconds).\n",myClock,((float)myClock)/CLOCKS_PER_SEC);
    #endif
    return 0;
}