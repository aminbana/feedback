In this problem, there are two main solutions: dynamic programming and greedy algorithm.
Dynamic programming solution: $dp_i$ — the minimum number of meters that need to be swum to reach the $i$-th cell. The base case of the dynamic programming is $dp_0 = 0$. The update rule is: $dp_i min= dp_{i-1} + 1$, if $A_{i-1}='W'$, and also $dp_i min= dp_j$ for all such $j$ that $A_j='L'$ or $j = 0$ and $max(0, i - m) \le j < i$.
Time complexity of the solution: $O(nm)$.
Greedy algorithm solution: If we can jump, we want to jump to the shore if possible. If we can't, we want to jump to any log ahead to jump from it later. If we can't, we jump as far as possible to avoid crocodiles and swim as little as possible.
Time complexity of the solution: $O(n)$.
