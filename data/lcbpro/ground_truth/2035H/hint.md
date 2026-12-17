We can rephrase the problem as sorting $b^{-1}(a)$.
First, it is impossible to sort the permutation $[2, 1]$ because no operations you make affect the permutation.
Instead of completely sorting it we can get it to a semi sorted state in $n + 1$ moves. This semi sorted state will be: some pairs of non-intersecting adjacent elements will be swapped and $n$ will always be in its position at the very end.
ex: $[2, 1, 3, 5, 4, 6]$ where $1, 2$ are swapped and $4, 5$ are swapped
How we can reach the semi sorted state?
We will try to build this up in the prefix from largest element to smallest element. To move $x$ at index $i$ to the front we can do an operation on $i + 1$ if $i < n$.
Because our sorted state condition requires $n$ to be at the front, if $i = n$ and $x = n$ we can make a query on position $1$ and then position $3$ to insert it into the front.
If $i = n$ we can move $x - 1$ to the front and then $x$. Let $i'$ be the new position of $x$ after moving $x - 1$ to the front. If $i' = n$, we can move $x$ to it's correct position by doing the operation on position $1$. Otherwise, we can do the operation on position $i' + 1$ and insert it into the front.
From here we can make $n - 1$ more operations on either position $n$ or $n - 1$ depending on which one we need to send to the front to sort it properly.
We now need to be able to simulate the following operations efficiently.
1. Do the operation on index $i$.
2. Find the index of element $v$.
3. Find the element at index $i$.
This can be done in $O(\log n)$ amortized per operation using an implicit BBST using a treap or splay. Alternatively, we can index each value by $\text{current time} - \text{position}$. The general rotation to the right does not affect this index, but the positions that do not just shift to the right by $1$ must be manually updated. This takes $O(1)$ per update and $O(1)$ per query (for more information, read the code). Depending on the data structure used, the final complexity is either $O(n)$ or $O(n \log n)$.
