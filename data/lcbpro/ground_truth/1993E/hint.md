Solution
First, let's extend the original matrix by one unit in rows and columns (which means there's an additional $(n+1)$-th row and $(m+1)$-th column). Then, assign $a[i][m+1] = f(i)$ (xorsum of the $i$-th row) and $a[n+1][j] = g(j)$ (xorsum of the $j$-th column). That way, the operation is simplified as follows:
• The first-type operation becomes swapping the $i$-th row with the $(n+1)$-th row.
• The second-type operation becomes swapping the $j$-th column with the $(m+1)$-th column.
Why?
As we know, the first-type operation is to select any row $i$, then assign $a[i][j] = g(j)$ for all index $j$. But after the matrix extension, the value of $g(j)$ is also $a[n+1][j]$ so it means replacing the $i$-th row with the $(n+1)$-th one.
But we also need to care about the new value of $g(j)$ for future operations right? Surprisingly, the new value of $g(j)$ is nowhere strange, just the old value of element $a[i][j]$ being replaced right before! This takes advantage of the fact that if we perform the operation on the same row twice, the row become unchanged. After swapping two rows, the value of $a[n+1][j]$ then again become $g(j)$ of the new matrix.
The change of the second-type operation can be proven the same way.
That way, the matrix can be constructed by the permutation of rows, and the permutation of columns (as we can swap them however we want). After all operations, let's say the rows ordered from the top to the bottom are $r_1, r_2, \dots, r_{n+1}$. Similarly, the columns ordered from the left to the right are $c_1, c_2, \dots, c_{m+1}$.
Next thing to consider is: $\text{beauty(a)} = R + C$ — the beauty of the matrix, where:
• $R = \sum\limits_{i=1}^n \sum\limits_{j=2}^m \big|a[i][j] - a[i][j-1]\big|$ — sum of adjacent cells on the same row.
• $C = \sum\limits_{j=1}^m \sum\limits_{i=2}^n \big|a[i][j] - a[i-1][j]\big|$ — sum of adjacent cells on the same column.
Note that we include neither the $(n+1)$-th row nor the $(m+1)$-th column when calculating $R$ and $C$. That being said, after all operations, the $r_{n+1}$-th row and the $c_{m+1}$-th column is excluded and do not make any effect in further calculations anymore.
After that, we calculate two arrays:
• $dr[u][v] =$ sum of differences between $u$-th row and $v$-th row.
• $dc[u][v] =$ sum of differences between $u$-th column and $v$-th column.
Then, we'll rewrite the formulas of $R$ and $C$ as: $R = \sum\limits_{i=2}^n dr[r_{i-1}][r_i]$ and $C = \sum\limits_{i=2}^m dc[c_{i-1}][c_i]$. From now on, calculating $R$ and $C$ is as easy as solving the Travelling Salesman Problem: finding a good permutation $r_1, \dots, r_n$ that produces the minimum $R$, and a good permutation $c_1, \dots, c_n$ that produces the minimum $C$. At the end, by summing $R + C$ we got the $\text{beauty}$ for a fixed excluded row and column for the matrix $a$.
Time complexity: $O((n+1)(m+1)^22^{m+1} + (m+1)(n+1)^22^{n+1})$, or just $O(n^32^n)$.
