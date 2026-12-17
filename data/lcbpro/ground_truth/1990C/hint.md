Solution
Simulate the process twice. After that, every further operation just shifts the array one position to the right.
After the first operation, $a$ is non-decreasing, because the $\operatorname{MAD}$ of a longer prefix is never smaller.
After the second operation, every nonzero value except possibly the largest one appears at least twice. To see this, let $v$ be a nonzero value in the new array and $w$ the next larger one. In the sorted array before this operation, $v$ has its second occurrence at some position $p$, and $w$ has its second occurrence at some position $q$. The first occurrence of $w$ is at $q-1 \gt p$. The new array equals $v$ exactly on the positions $p,p+1,\ldots,q-1$, which are at least two positions.
Now consider one more operation on such an array. If $a_i=a_{i-1}$, then $b_i=a_{i-1}$. If $a_i \gt a_{i-1}$, then $a_i$ has appeared only once so far, while $a_{i-1}$ is not the largest value and has therefore already appeared at least twice (or is $0$), so again $b_i=a_{i-1}$. Hence the operation is a shift to the right: a $0$ enters at the front and the last element drops out. The property is preserved, so all later operations are shifts as well.
Therefore:
• Do the operation twice, adding the sum of the array to the answer before each of the two operations.
• In the resulting array, the element at position $i$ is counted once for each of the positions $i,i+1,\ldots,n$ before it drops out, so it adds $a_i\cdot(n-i+1)$ to the answer.
One operation takes $O(n)$: go from left to right, count the occurrences of each value, and keep the largest value whose count has reached $2$.
The answer can be of order $n^3$, so use 64-bit integers.
Time complexity: $O(n)$ per test case.
