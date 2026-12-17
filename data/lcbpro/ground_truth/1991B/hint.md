Hint 1
Consider $b_{i - 1} | b_i$.
Solution
Let's construct an array $a$ using the formula $a_i = b_{i - 1} | b_i$ (assuming $b_0$ and $b_n$ are $0$). We then verify the condition $b_i = a_i \& a_{i + 1}$ for $1 \le i < n$. If any condition fails, then such an array $a$ does not exist.
Explanation
Using the above construction method, we get: $$a_i \& a_{i + 1} = (b_{i - 1} | b_i) \& (b_i | b_{i + 1}) = b_i | (b_{i - 1} \& b_{i + 1})$$
If for any $i$, $b_i | (b_{i - 1} \& b_{i + 1}) \neq b_i$, then the constructed array $a$ does not satisfy the required condition. This indicates that there exists a bit in $b$ where $b_{i - 1} = 1$, $b_i = 0$, and $b_{i + 1} = 1$, which can prove there is no solution.
Proof
If $a_{i - 2} \& a_{i - 1} = b_{i - 1} = 1$, then $a_{i - 1} = 1$. Similarly, since $a_i \& a_{i + 1} = b_i = 1$, then $a_i = 1$. However, $a_{i - 1} \& a_i = 1 \& 1 = 1$, which contradicts $b_i = 0$. Therefore, this configuration is unsolvable.
This shows that our construction method can construct a valid array $a$, except in cases where the above bit configuration in $b$ makes it unsolvable.
