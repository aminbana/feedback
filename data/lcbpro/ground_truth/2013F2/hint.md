## F1. Game in Tree (Easy Version)

Solution
First, let's understand how the game proceeds. Alice and Bob start moving toward each other along the path from vertex $1$ to vertex $u$. At some vertex, one of the players can turn into a subtree of a vertex that is not on the path $(1, u)$. After this, both players go to the furthest accessible vertex.
Let the path from vertex $1$ to vertex $u$ be denoted as $(p_1, p_2, \dots, p_m)$, where $p_1 = 1$ and $p_m = u$. Initially, Alice is at vertex $p_1$ and Bob is at vertex $p_m$.
For each vertex on the path $(p_1, p_2, \dots, p_m)$, we define two values:
• $a_i$ — the number of vertices that Alice will visit if she descends into the subtree of vertex $p_i$ that does not lie on the path $(1, u)$;
• $b_i$ — the number of vertices that Bob will visit if he descends into the subtree of vertex $p_i$ that also does not lie on this path.
Let the distance to the furthest vertex in the subtree of vertex $p_i$ be denoted as $d_{p_i}$. Then:
• $a_i = d_{p_i} + i$ — the number of vertices Alice can visit if she descends into the subtree at vertex $p_i$.
• $b_i = d_{p_i} + m — i + 1$ — the number of vertices Bob can visit if he descends into the subtree at vertex $p_i$.
Now, consider what happens if Alice is at vertex $p_i$ and Bob is at vertex $p_j$. If Alice decides to descend into the subtree of vertex $p_i$, she will visit $a_i$ vertices. Meanwhile, Bob can reach any vertex on the segment $(p_i, p_{i+1}, \dots, p_j)$. It is advantageous for Bob to descend into the subtree of the vertex with the maximum value of $b_k$, where $k \in [i+1, j]$.
Therefore, it is beneficial for Alice to descend into the subtree of vertex $p_i$ if the following condition holds: $a_i \gt \max(b_{i+1}, b_{i+2}, \dots, b_j)$ Otherwise, she should move to vertex $p_{i+1}$.
The situation for Bob is similar: he will descend into the subtree of vertex $p_j$ if the condition analogous to Alice's condition holds for him.
To efficiently find the maximum on the segment $(p_{i+1}, \dots, p_j)$, one can use a segment tree or a sparse table. This allows finding the maximum in $O(\log n)$ for each query, resulting in an overall time complexity of $O(n \log n)$.
However, it can be proven that instead of using a segment tree or sparse table, one can simply iterate through all vertices on the segment and terminate the loop upon finding a greater vertex. This approach will yield a solution with a time complexity of $O(n)$.

## F2. Game in Tree (Hard Version)

Solution
Read the Solution of the easy version of the problem.
The path $(u, v)$ can be divided into two vertical paths $(1, u)$ and $(1, v)$. We will solve for the vertices on the path $(1, u)$, while the path $(1, v)$ is solved similarly.
For each vertex on the path $(1, u)$, we define two values:
• $fa_i$ — the first vertex at which Alice will win if she descends into the subtree when Bob starts at vertex $p_i$.
• $fb_i$ — the first vertex at which Bob will win if he descends into the subtree when he starts at vertex $p_i$.
The claim is that it is beneficial for Alice to descend into the subtree at vertex $v$ only over a certain segment of vertices from which Bob starts. A similar claim holds for Bob.
Now, for each of Alice's vertices, we need to determine the segment where it is beneficial to descend. The left boundary of the segment for vertex $p_i$ will be $2 \cdot i$, since Alice will always be on the left half of the path. It is easy to notice that the right boundary of the segment can be found using binary search.
We redefine the value $b_i$ to be $d_{p_i} - i$. To check whether it is beneficial for us to descend into the subtree for a fixed midpoint $mid$, we need to satisfy the following condition: $a_i \gt \max(b_{i+1}, b_{i+2}, \ldots, b_{mid - i}) + mid.$
Let $(l_j, r_j)$ denote the segment where it is beneficial for Alice to descend if Bob starts at vertex $p_j$. Then the value $fa_i$ will be the minimum position $j$ such that $l_j \leq i \leq r_j$; this can be found using a set.
The value $fb_i$ is calculated similarly.
Alice wins at vertex $p_i$ if $fa_i \leq i - fb_i$; otherwise, Bob wins.
To efficiently find the maximum on the segment, a sparse table can be used. Additionally, using sets and binary searches gives us a time complexity of $O(n \log n)$.
