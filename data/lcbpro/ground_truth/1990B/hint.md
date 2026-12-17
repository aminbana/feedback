Solution
Construct the array as follows:
• Set $a_i=1$ for all $y\le i\le x$.
• To the left of $y$, alternate starting with $-1$ next to $y$: $a_{y-1}=-1$, $a_{y-2}=1$, $a_{y-3}=-1$, and so on.
• To the right of $x$, alternate starting with $-1$ next to $x$: $a_{x+1}=-1$, $a_{x+2}=1$, $a_{x+3}=-1$, and so on.
Let $s_i=a_1+\ldots+a_i$. We show that the maximum prefix position is $x$.
After position $x$, the prefix sums are $s_x-1,s_x,s_x-1,s_x,\ldots$, so they never exceed $s_x$. An equal value does not matter, because the smallest index is taken.
From $y$ to $x$ the prefix sums strictly increase, so those before $x$ are smaller than $s_x$.
Before $y$ there are two cases. If $y-1$ is even, the array starts with $1,-1,1,-1,\ldots$, so these prefix sums are at most $1$ and $s_{y-1}=0$. If $y-1$ is odd, it starts with $-1,1,-1,\ldots$, so they are at most $0$ and $s_{y-1}=-1$. Since $x \gt y$, the middle block has at least two ones, so $s_x\ge s_{y-1}+2$, which is at least $2$ in the first case and at least $1$ in the second. In both cases $s_x$ is strictly larger than every earlier prefix sum.
The construction is symmetric, so the same argument on the reversed array shows that the maximum suffix position is $y$.
Time complexity: $O(n)$ per test case.
