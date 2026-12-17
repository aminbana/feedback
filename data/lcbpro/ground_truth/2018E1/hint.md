Solution
Let's write a function max_k(m), which returns the maximum $k$ such that there exists a partition of $k$ valid sets containing $m$ intervals each. max_k works in $O(n \log n)$ in the following way (using a lazy segment tree):
• (wlog) $r_i \leq r_{i+1}$;
• for each $i$ not intersecting the previous subset, add $1$ on the interval $[l[i], r[i]]$;
• as soon as a point belongs to $m$ intervals, they become a subset;
• return the number of subsets.
For a given $k$, you can binary search the maximum $m$ such that max_k(m) $\geq k$ in $O(n \log^2 n)$.
The problem asks for the maximum $mk$. Since $mk \leq n$, for any constant $C$ either $m \leq C$ or $k \leq n/C$. For $C = (n \log n)^{1/2}$, the total complexity becomes $O((n \log n)^{3/2})$, which is enough to solve 2018E1 - Complex Segments (Easy Version). You can also find max_k(m) for all $m$ with a divide and conquer approach, and the complexity becomes $O(n \sqrt n \log n)$ (see here).
Now let's go back to max_k(m). It turns out you can implement it in $O(n \alpha(n))$.
First of all, let's make all the endpoints distinct, in such a way that two intervals intersect if and only if they were intersecting before.
Let's maintain a binary string of size $n$, initially containing only ones, that can support the following queries:
• set bit in position $p$ to 0;
• find the nearest 1 to the left of position $p$.
This can be maintained with DSU, where the components are the maximal intervals containing 100...00.
Now let's reuse the previous solution (sweeping $r$ from left to right), but instead of a segment tree we will maintain a binary string with the following information:
• the positions $\gt r$ store 1;
• the positions $\leq r$ store 1 if and only if the value in that position (in the previous solution) is a suffix max.
So the queries become:
• add $1$ to $[l, r]$:
• $r$ changes, so you have to set elements in $[r'+1, r-1]$ to $0$;
• the only other element that changes is the nearest 1 to the left of position $l$, which does not represent a suffix max anymore.
• find the maximum: it's equal to the number of suffix maximums, which depends on $r$ and on the number of components.
This solution allows us to replace a $O(\log n)$ factor with a $O(\alpha(n))$ factor.
Complexity: $O(n \sqrt n \alpha(n))$
[Bonus: there exists a data structure faster than DSU to solve the subproblem above, so you can solve the problem in $O(n \sqrt n)$. See here.]
