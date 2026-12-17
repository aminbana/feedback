Read the hints.
From the hints, you may understand that, when given the degrees of each node, you can get the initial beauty of a matrix in $\mathcal O(n)$. To quickly perform topological sort, you should use addition tags to maintain the degrees of each node. Also, this is equal to sorting them by degrees.
Brute-force traversal of each edge solves in $\mathcal O(n^3)$. First, let's try to solve the problem in $\mathcal O(n^2)$.
In the Case of Initial Beauty is not $0$
For an inverted edge between column $i$ and row $j$, we claim that the beauty is still not $0$ if and only if column $i$ and row $j$ are in adjacent layers in the initial topological sort.
If they are not in adjacent layers, WLOG let the initial direction be $i \to j$. Since it's a bipartite graph, we can't get $i \to x \to j$, but we can definitely get $i \to x \to y \to j$. If the edge is inverted, then there exists a cycle: $i \to x \to y \to j \to i$, which means that the beauty becomes $0$. Otherwise, it can also be proved that no new cycle is created.
Since the answer is $\displaystyle\prod_{i=1}^n [\sum_{j=1}^n \text{ColOutdeg}(j) = i]! \cdot \prod_{i=1}^n [\sum_{j=1}^n \text{RowOutdeg}(j) = i]!$, a modification will only lead to changes in $\mathcal O(1)$ terms, and can therefore be easily calculated.
In the Case of Initial Beauty is $0$
Note that this is a full bipartite graph. This means, if there is a cycle, then there must be a cycle of exactly $4$ vertices.
Proof:
If we can find the cycle of any number of vertices, we can get a cycle of $4$ vertices, and after that we can simply try to invert only the $4$ edges and sum the answer up, otherwise the cycle still exists. The problem is turned down to how to find a cycle.
We can try to DFS from each vertex. If a cycle is found, it will contain no more than $2m$ edges, and we can do as the proof does to reduce the number of edges (so that the size eventually becomes $4$).
$\rule{1000px}{1px}$
Then, let's move on to $\mathcal O(n + m)$ (In fact, $\mathcal O((n + m)\log n)$ solutions may pass as well).
In the Case of Initial Beauty is not $0$
Let's assume that all the blocks are from being $\tt 2$ to being $\tt 1$, and then you can calculate the answer efficiently enough. Then, brute go over the $\tt 1$ blocks and recalculate its contribution to the answer.
In the Case of Initial Beauty is $0$
Since the topo sorting is done halfway (some nodes are first extracted as previous "layers"), we need to flip an edge to continue. At the moment, however, no remaining vertices have an indegree of $0$. Then, after a flip, there should be a vertex with an indegree of $0$ (otherwise the beauty remains $0$ and we skip it). From this point of view, if there is no vertex with an indegree of $1$, then the beauty will always be $0$ after one flip.
If there is a node with an indegree of $1$ (assume that it is $u$), we can easily find a cycle of $4$ vertices containing $u$:
• We find the only node $x$ satisfying $x \to u$.
• We find a node $y$ satisfying $y \to x$.
• We find a node $z$, again, satisfying $z \to y$.
• There must be $u \to z$ since the indegree of $u$ is only $1$.
There are some other ways to find the cycle. For example, you are just going to find a
pattern, and after selecting a node, you can do sweepline on all the $m$ occurrences of $\tt 1$. If you implement it well, it is also in linear time.
Time complexity: $\mathcal O(n + m)$.
