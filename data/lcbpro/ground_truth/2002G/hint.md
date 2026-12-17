Tutorial
The problem hints strongly at meet in the middle, at each side, there will be $O(2^n)$ paths. The twist is on merging: we are given two sequence of sets $S_1,S_2,\cdots$ and $T_1,T_2,\cdots$, we have to find the maximum $\textrm{MEX}(S_i\cup T_j)$.
If we enumerate over the maximum MEX $P$, we only need to check whether there exists two sets such that $\{ 0,1,\cdots,P-1\} \subseteq S_i\cup T_j$.
Instead of meeting at $n$, we perform meet in the middle at the partition of $Bn$ and $(2-B)n$. For each $S_i$, we put all its subsets $S^\prime_i$ into a hashmap. When checking MEX $P$, we iterate over all $T_j$, and check whether $\{ 0,1,\cdots,P-1\} -T_j$ is in the hashmap. This gives us a $O((2^{2Bn}+2^{(2-B)n})\cdot n)$ solution, which is optimal at $B=\frac23$, where the complexity is $O(2^{\frac43}\cdot n)$.
We can substitute enumerating $P$ with binary search, yielding $O(2^{\frac43n}\cdot\log n)$, or checking whether $P$ can be increased each time, yielding $O(2^{\frac43n})$.
Instead of hashmaps, you can also insert all $S$ and $T$'s into a trie, and run a brute force dfs to search for MEX $P$. It can be proven that the complexity is also $O(2^{\frac43n}\cdot n)$.
The intended solution is $O(2^{\frac43 n})$, however solutions that have slightly higher complexity can pass with good optimizations.
Time complexity: $O(2^{\frac43n})$.
