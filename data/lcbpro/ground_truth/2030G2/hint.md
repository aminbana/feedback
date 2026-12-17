Solution (Easy Version)
To find the score of a set of intervals $([l_1, r_1], [l_2, r_2], \ldots, [l_v, r_v])$, we follow these steps:
Initially, the score is set to $0$.
We perform the following process repeatedly:
• Let $x$ be the interval with the smallest $r_i$ among all active intervals.
• Let $y$ be the interval with the largest $l_i$ among all active intervals.
• If $r_x \lt l_y$, add $l_y - r_x$ to the score, mark intervals $x$ and $y$ as inactive, and continue the process.
• If $r_x \geq l_y$, stop the process.
At the end of this process, all active intervals will intersect at least one common point.
Now, we need to prove that the process indeed gives us the minimum possible score. We can prove this by induction.
Let $S$ be some set of intervals, and let $x$ and $y$ be the intervals defined above. Consider the set $S' = S \setminus {x, y}$ (i.e., $S'$ is the set $S$ excluding $x$ and $y$). We claim that:
$\text{score}(S) \geq \text{score}(S') + \text{distance}(x, y)$
This is true because, for $x$ and $y$ to intersect, we must perform at least $\text{distance}(x, y)$ operations. Our construction achieves the lower bound of $\text{score}(S') + \text{distance}(x, y)$. Thus,
$\text{score}(S) = \text{score}(S') + \text{distance}(x, y)$
During the process, we pair some intervals (possibly none). Specifically, in the $k$-th step, we pair the interval with the $k$-th smallest $r_i$ with the interval having the $k$-th largest $l_j$, and add the distance between them to the score.
In the problem G1, we can compute the contribution of each pair of intervals as follows:
Suppose we consider a pair $(i, j)$. Without loss of generality, assume that $r_i \lt l_j$.
The pair $(i, j)$ will be considered in some subset $S$ if there are exactly $x$ intervals $p$ such that $r_p \lt r_i$ and exactly $x$ intervals $p$ such that $l_p \gt l_j$, for some non-negative integer $x$.
Let there be $g$ intervals $p$ such that $r_p \lt r_i$ and $h$ intervals $p$ such that $l_p \gt l_j$.
For $(i, j)$ to be paired in some subset $S$, we must choose $x$ intervals from the $g$ intervals on the left and $x$ intervals from the $h$ intervals on the right, for some non-negative integer $x$. There are no restrictions on the remaining $n - 2 - g - h$ intervals.
Therefore, the contribution of $(i, j)$ is:
$\sum_{x = 0}^{g} (l_j - r_i) \cdot \binom{g}{x} \cdot \binom{h}{x} \cdot 2^{n - 2 - g - h}$
We can simplify this sum using the identity:
$\sum_{x = 0}^{g} \binom{g}{x} \cdot \binom{h}{x} = \binom{g + h}{g}$
(This is a form of the Vandermonde Identity.)
Thus, the contribution of $(i, j)$ becomes:
$(l_j - r_i) \cdot \binom{g + h}{g} \cdot 2^{n - 2 - g - h}$
This can be computed in $O(1)$ time.
Note that in the explanation above, we assumed that the interval endpoints are distinct for simplicity. If they are not, we can order the intervals based on their $l_i$ values to maintain consistency.
Solution (Hard Version)
Let us find the contribution of $r[i]$, the right endpoint of $i$-th interval.
Let $x$ be the number of intervals $j$ such that $r[j] \lt r[i]$, and let $y$ be the number of intervals $j$ such that $l[j] \gt r[i]$.
To determine the contribution of $r[i]$ to the final answer, we consider selecting $p$ intervals from the $x$ intervals to the left and $q$ intervals from the $y$ intervals to the right, with the constraint that $p \lt q$. We require $p \lt q$ so that interval $i$ is paired with some other interval on the right (as discussed in the solution for G1). Therefore, the contribution of $r[i]$ can be expressed as:
$\text{Contribution} = -r[i] \cdot \text{ways}(x, y) \cdot 2^{n - 1 - x - y}$
Here, $\text{ways}(x, y)$ represents the number of valid selections where $p \lt q$.
Calculating $\text{ways}(x, y)$
To compute $\text{ways}(x, y)$, we can use the Vandermonde identity to simplify the expression:
$\text{ways}(x, y) = \sum_{\substack{0 \leq p  \lt  q \leq y}} \binom{x}{p} \binom{y}{q}$
This can be rewritten as:
$\text{ways}(x, y) = \sum_{p=0}^{x} \sum_{k=1}^{y} \binom{x}{p} \binom{y}{p + k}$
Define the function $g(k)$ as:
$g(k) = \sum_{p=0}^{x} \binom{x}{p} \binom{y}{p + k}$
By applying the Vandermonde identity, we get:
$g(k) = \binom{x + y}{x + k}$
Thus, the total number of ways is:
$\text{ways}(x, y) = \sum_{k=1}^{y} \binom{x + y}{x + k}$
We can simplify this summation using the property of binomial coefficients:
$\text{ways}(x, y) = 2^{x + y} - h(x + y, x)$
where the function $h(p, q)$ is defined as:
$h(p, q) = \sum_{i=0}^{q} \binom{p}{i}$
Efficient Computation of $h(p, q)$
Note that:
$h(p, q) = 2 \cdot h(p - 1, q) - \binom{p - 1}{q}$
Suppose throughout the solution, we call the function $h(p, q)$ $d$ times for pairs $(p_1, q_1), (p_2, q_2), \ldots, (p_d, q_d)$, in that order. We can observe that:
$\sum_{i=2}^{d} |p_i - p_{i-1}| + |q_i - q_{i-1}| = O(n)$
Since $h(p_i, q_i)$ can be computed from $h(p_{i-1}, q_{i-1})$ in $|p_i - p_{i-1}| + |q_i - q_{i-1}|$ operations, the amortized time complexity for this part is $O(n)$.
Final Contribution
Combining the above results, the contribution of $r[i]$ to the answer is:
$-r[i] \cdot \left(2^{x + y} - h(x + y, x)\right) \cdot 2^{n - 1 - x - y}$
A similar calculation can be applied to the contribution of $l[i]$. By summing these contributions across all relevant intervals, we obtain the final answer.
