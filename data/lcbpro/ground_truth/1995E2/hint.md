## E1. Let Me Teach You a Lesson (Easy Version)

Hint 1
Consider cases of odd and even $n$. Which one is simpler?
Answer to Hint 1
Even. In this case you can solve the problem for the opposite desks independently. From now on $n$ is odd.
Why independently?
Let a desk have knights with intelligence $a$, $b$ and the opposite one with $c$, $d$. Since $(a + b) + (c + d) = (a + c) + (b + d)$, the minimal total intelligence on these desks is greater iff the maximal total intelligence is less.
Hint 2
If you reorder desks/knights in a way that you swap neighbors (i.e. $2$ with $3$, $4$ with $5$, ..., $2 n$ with $1$) instead of opposite knights, it'll probably become easier to think about this problem. We will use this notation from now on.
Hint 3
You're allowed to run in $O(n^2)$. Wouldn't it have sense to fix some entity and solve in linear time for fixed entity?
Answer to Hint 3
Fix the minimal (maximal) desk and the knights who are sitting at it (if the original knights were swapped or not). You'll need to find the minimal maximum on a desk for $4 n$ such cases.
Hint 4
DP.
Solution
(Read the hints.) Let the fixed desk have index $k$. Let $dp_{i, b}$ (where $i$ is the index of the desk and $b$ is $0$ / $1$ which indicates whether the knight $2 i$ was swapped) be the minimal maximum that can be achieved on a segment from $k$ to $i$ (satisfying bit $b$ and the fact that the desk $k$ is actually minimal). Then you can easily make transitions $dp_{i, 0}, dp_{i, 1} \to dp_{i + 1, 0}, dp_{i + 1, 1}$. In the end you'll just need to check $dp_{k - 1, b'}$ where $b'$ indicates whether the knight $2 * k - 1$ was swapped in our choice.
(All the indices for the desks are taken modulo $n$ and all the indices for the knights are taken modulo $2 n$.)
Time complexity: $O(n^2)$, but the constant is large and $O(n^2\log n)$ solutions with binary search are unlikely to pass.

## E2. Let Me Teach You a Lesson (Hard Version)

Hint 0
Read the first two hints to E1.
Hint 1
There are $4 n$ possible desks in total. One of them will be the minimal desk and another one will be the maximal. What is the common-used technique for such problems?
Answer to Hint 1
Sort them and then use two pointers.
Hint 2
The data structure you need is very famous.
Solution
(Read the hints.) Assign a boolean matrix $2 \times 2$ to each of the desks. Rows correspond to the first knight at the desk (two rows for each of the events "the knight was swapped" / "the knight was not swapped"), columns correspond to the second one. The value in the intersection is true if under current restrictions (minimum and maximum) both events can happen, i.e. the result on the desk is between minimum and maximum.
What is a (boolean) multiplication of matrices from $d_l$ to $d_r$?
Answer
The matrix where the rows correspond to the knight $2 d_l - 1$ and the columns correspond to the knight $2 d_r$.
To determine whether it's possible to swap the knights under current restrictions you can just multiply all the matrices and check if there are ones on the main diagonal. Now using two pointers and a segment tree on these matrices you can solve the problem (basically, when you leave some option for a desk in the sorted array of options, you change one of the values of this matrix from $1$ to $0$, and vice versa).
