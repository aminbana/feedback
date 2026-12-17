Solution
Alice wins if and only if some value appears an odd number of times in $a$.
Choosing a value sets $mx$ to it, so from then on only elements that are at least as large can be chosen.
If every value appears an even number of times, Bob wins by copying: whenever Alice takes an element with value $v$, an odd number of copies of $v$ is left, so Bob can take another $v$. After that, every value that can still be chosen again has an even number of copies left. Bob can always answer, so Alice is the first one who cannot move.
If some value appears an odd number of times, let $v$ be the largest such value. Alice takes one copy of $v$. Now $mx=v$, and every value $\ge v$ has an even number of copies left. This is the situation above with Bob to move, so Bob loses.
So count the occurrences of each value and print "YES" if any count is odd, and "NO" otherwise.
Time complexity: $O(n)$ per test case.
