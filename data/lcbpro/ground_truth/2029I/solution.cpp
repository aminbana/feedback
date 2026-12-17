#include <stdio.h>
#include <string.h>

#define N	5000
#define M	5000//ds

long long min(long long a, long long b) { return a < b ? a : b; }

int main() {
	int t;

	scanf("%d", &t);
	while (t--) {
		static int aa[N], kk[N];
		static long long ans[M + 1];
		int n, m, k, i, i_, j, j_;
		long long s, t, u, c, v, x, x_, y;

		scanf("%d%d%lld", &n, &m, &u);
		s = 0;
		for (i = 0; i < n; i++) {
			scanf("%d", &aa[i]);
			s += aa[i];
		}
		x = 0, y = s;
		for (i = 0; i < n; i++)
			x += (long long) aa[i] * aa[i] * n;
		for (k = 1; k <= m; k++)
			ans[k] = x - s * s;
		for (t = 0; t <= n * m * 2; t += 2) {
			c = u * (s * 2 + t * u);
			memset(kk, 0, n * sizeof *kk);
			for (k = 1; k <= m; k++) {
				x_ = 0, i_ = 0, j_ = -1;
				x = 0;
				for (i = 0, j = 0; j < n; j++) {
					v = c - u * (aa[j] * 2 + u * (kk[j] * 2 + 1)) * n;
					if ((x += v) < 0)
						x = 0, i = j + 1;
					else {
						if (x_ < x)
							x_ = x, i_ = i, j_ = j + 1;
					}
				}
				x = 0;
				for (i = n - 1, j = n - 1; j >= 0; j--) {
					v = u * (aa[j] * 2 + u * (kk[j] * 2 - 1)) * n - c;
					if (kk[j] == 0 || (x += v) < 0)
						x = 0, i = j - 1;
					else {
						if (x_ < x)
							x_ = x, i_ = i, j_ = j - 1;
					}
				}
				if (x_ > 0) {
					while (i_ < j_)
						kk[i_++]++;
					while (i_ > j_)
						kk[i_--]--;
				}
				x = 0, y = 0;
				for (i = 0; i < n; i++) {
					x += (aa[i] + u * kk[i]) * (aa[i] + u * kk[i]) * n;
					y += aa[i] + u * kk[i];
				}
				ans[k] = min(ans[k], x - y * y);
			}
		}
		for (k = 1; k <= m; k++)
			printf("%lld ", ans[k]);
		printf("\n");
	}
	return 0;
}