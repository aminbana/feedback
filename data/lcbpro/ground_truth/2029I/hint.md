Solution
Key Observation. Suppose we have an array $b$ and a function $f(x)=\sum (b_i-x)^2$, then the minimum value of $f(x)$ is the variance of $b$.
Proof. This is a quadratic function of $x$, and the its symmetry axis is $x=\frac{1}{n}\sum b_i$. So the minimum value is $f\left(\frac{1}{n}\sum b_i\right)$. That is exactly the definition of variance.
Thus, we can enumerate all possible $x$-s, and find the minimum $\sum (a_i-x)^2$ after the operations, then take the minimum across them. That will give the correct answer to the original problem. Note that there are only $\mathcal{O}(n\cdot m)$ possible $x$-s.
More formally, let $k_{x,c}$ be the minimum value of $\sum (a_i-x)^2$ after exactly $c$ operations. Then $\mathrm{ans}_i=\displaystyle\min_{\text{any possible }x} k_{x,i}$.
So we only need to solve the following (reduced) problem:
• Given a (maybe non-integer) number $x$. For each $1\le i\le m$, find the minimum value of $\sum (a_i-x)^2$ after exactly $i$ operations.
To solve this, we can use the MCMF model:
• Set a source node $s$ and a target node $t$.
• For each $1\le i\le n$, add an edge from $s$ to $i$ with cost $0$.
• For each $1\le i\le n$, add an edge from $i$ to $t$ with cost $0$.
• For each $1\le i \lt n$, add an edge from $i$ to $i+1$ with cost being a function $\mathrm{cost}(f)=(a_i+f-x)^2-(a_i-x)^2$, where $f$ is the flow on this edge.
• Note that the $\mathrm{cost}$ function is convex, so this model is correct, as you can split an edge into some edges with cost of $\mathrm{cost}(1)$, $\mathrm{cost}(2)-\mathrm{cost}(1)$, $\mathrm{cost}(3)-\mathrm{cost}(2)$, and so on.
Take a look at the model again. We don't need to run MCMF. We can see that it is just a process of regret greedy. So you only need to find the LIS (Largest Interval Sum :) ) for each operation.
Thus, we solved the reduced problem in $\mathcal{O(n\cdot m)}$.
Overall time complexity: $\mathcal{O}((n\cdot m)^2)$ per test case.
Reminder: don't forget to use __int128 if you didn't handle the numbers carefully!
