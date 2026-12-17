Solution
Dyeing every non-empty row separately costs one operation per row with $a_i \gt 0$. We look at when $2\times2$ squares can save operations.
Two squares that lie on the same two rows $i,i+1$ can be replaced by dyeing these two rows. So we may assume that at most one square covers each pair of adjacent rows. Also, if a row is dyed as a whole, a square touching it can be replaced by dyeing the other row of that square. So we may assume that no square touches a dyed row.
The squares then form chains: rows $l,l+1,\ldots,r$ where each pair of adjacent rows shares one square. A chain uses $r-l$ operations for $r-l+1$ rows, so it saves exactly one operation.
Which chains are possible?
• The first and the last row are touched by only one square, so $a_l\le2$ and $a_r\le2$, and their squares must cover columns $1,2$.
• A row in between is touched by two squares, so it must have $a_i\le4$. If such a row has $a_i\le2$, the chain can be shortened to end there, so we may assume $a_i$ is $3$ or $4$. Then one of its squares must cover column $1$ and the other one column $3$.
• So the squares alternate between columns $1,2$ and columns $3,4$. The first and the last square both cover columns $1,2$, so the number of squares is odd, which means that the number of rows in between is even.
The answer is the number of non-empty rows minus the maximum number of disjoint segments $[l,r]$ such that $a_l,a_r\in\{1,2\}$, all values strictly between them are $3$ or $4$, and there is an even number (possibly $0$) of values between them.
A greedy scan from top to bottom finds this, because it is always best to finish a segment as early as possible. Keep track of which columns of the current row are already white because of a square placed in the previous row: none, columns $1,2$, or columns $3,4$. For each row:
• If $a_i=0$: no operation, and the next row has nothing covered.
• If $a_i \gt 4$: dye the row (one operation), and the next row has nothing covered.
• Nothing covered: use one operation. If $a_i\le2$, place a square on columns $1,2$, so the next row has columns $1,2$ covered. Otherwise dye the row, so the next row has nothing covered.
• Columns $1,2$ covered: if $a_i\le2$, no operation is needed, and the next row has nothing covered. Otherwise place a square on columns $3,4$ (one operation), so the next row has columns $3,4$ covered.
• Columns $3,4$ covered: place a square on columns $1,2$ (one operation), so the next row has columns $1,2$ covered.
If a chain is never completed, its squares can be replaced by dyeing the rows for the same cost, so squares that would leave the grid are not a problem.
Time complexity: $O(n)$ per test case.
