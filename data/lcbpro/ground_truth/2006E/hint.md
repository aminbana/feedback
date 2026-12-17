Here're two lemmas that will be used in the solution.
Lemma 1: Among all the points on a tree with the greatest distance from a certain point, one of which must be one of the two endpoints of a certain diameter.
Lemma 2: After merging two trees, at least one new diameter is generated at the four endpoints of two certain diameters.
Obviously, we consider a subtree composed of the first $k$ points, which corresponds to a fully binary tree with a depth of $d$, and must have only one node with the smallest depth (otherwise it would not be connected). If the depth of the node with the smallest depth is greater than $1$, then we can reduce the depth of all nodes by $1$. It is easy to see that this will not cause conflicts, and $d$ should be reduced by $1$.
In this case, we obtain:
Conclusion 1: There must be a node corresponding to the root of a fully binary tree.
Meanwhile, due to the degrees of the nodes of a full binary tree, it is obtained that:
Conclusion 2: The node corresponding to the root should have a degree $\leq 2$; if there is a node with a degree $\gt 3$, then all subsequent queries should be $d = -1$.
We can consider the case where each point is the root, and due to the Lemma, we can obtain $d$ as the maximum distance from that point to the endpoints of two diameters, then plus $1$. Finally, select the point with degree $\leq 2$ that minimizes this maximum value as the root.
Brute practices can achieve $\mathcal O(n^2\log n)$ time. Consider optimization.
According to Lemma 2, each time a point is added, the diameter length either remains unchanged or increases by $1$. In the case of adding $1$, as mentioned earlier, we investigate the maximum distance of all points (temporarily ignoring their degrees).
If we consider real-time maintenance of its changes, it is obvious that if the new diameter distance is even, it is equivalent to a maximum distance of $+1$ for all points except for a subtree at the midpoint of the new diameter; otherwise, it is equivalent to a maximum distance of $+1$ for all points of the subtree at the midpoint of the original diameter. Pay attention to the subtrees mentioned, where the roots of the entire tree are variable, but this is not very important.
We can traverse and number all nodes in the DFS order, so that the subtree of each node is within an interval in such order. Therefore, an indefinite rooted subtree can also be represented by $\mathcal O(1)$ intervals. You can use a segment tree to facilitate the maintenance of the $+1$ operations.
In addition, considering the impact of degrees, we just need to increase the maximum distance of a $3$-degreed node by $+\inf$. Ultimately, at the end of each operation, we need only the global minimum value.
The time complexity is $O (n\log n)$.
