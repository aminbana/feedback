Solution
Note: in order to explain this solution easier, we'll suppose all arrays are 0-indexed.
If $n \le k$, we don't have to remove any segment since the statement only tell us to do it while the length of $a$ is greater than $k$. That way, the median of $a$ is fixed. Let's find a way to calculate this value without sorting the array.
Given an integer $x$. If $x$ is less than or equal to the median of $a$, then suppose we sort $a$ in increasing order, $x$ is somewhat to the left of $med(a)$. That means the number of elements greater than or equal to $x$ is more than the number of elements less than $x$. Using this observation, we can create another array $b$ of the same size as $a$, such that $b[i] = 1$ if $a[i] \ge x$, otherwise $b[i] = -1$. The trick here is if $sum(b) \gt 0$, then the condition $x \le med(a)$ is satisfied. Using this trick, we can easily binary search the median of $a$ by fixing value of $x$, checking if $sum(b) \gt 0$ and adjusting the value range of $med(a)$.
How about $n \gt k$. In this case, we'll keep using the same strategy as above. That is: fix the value of $x$, find a way to delete segments of $a$ so that the array $b$ has largest sum, check if that sum is greater than $0$ and adjust the value range of the answer.
Note that each time we delete a segment, the size of $a$ is reduced by $k$. We do that until $|a|\le k$. Let's call the final array $a$ after deleting segments $a'$. After some calculation, we come up with $|a'| = ((n-1)\bmod k) + 1$.
Also, it can be seen that the elements $a'[0], \dots, a'[m-1]$ (where $m = |a'|$) always originate from the elements $a[i_0], \dots, a[i_{m-1}]$ such that $i_0\equiv 0\pmod k, i_1\equiv 1\pmod k, \dots, i_{m-1}\equiv m-1\pmod k$.
Why?
Suppose we want to delete the segment $[i, i+k-1]$ from $a$. This operation shift all the elements from the right by $k$ units to the left, which means the indexes are subtracted by $k$ units. But if we only care about the indexes modulo $k$ before and after deleting the segments, shifting $k$ units doesn't change their modulos at all.
With all above observations, we come up with the following DP formula to find the optimal segment deletions:
• $dp[0] = b[0]$
• If $i\equiv 0\pmod k$ and $i \gt 0$, then $dp[i] = max(dp[i-k], b[i])$
• Otherwise $dp[i] = dp[i-1] + b[i]$. If $i \gt k$ then maximize $dp[i]$ by $dp[i-k]$
Then, the maximum sum of $b$ in the optimal deletions equals to $dp[n-1]$.
Time complexity: $O(n\log max(a))$.
