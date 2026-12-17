Solution
Let $dp_S$ be the probability such that exactly the points in $S$ have the message.
The answer is $\sum dp_S\cdot tr_S$, where $tr_S$ is the expected number of days before at least one vertex out of $S$ to have the message (counting from the day that exactly the points in $S$ have the message).
For transformation, enumerate $S,T$ such that $S\cap T=\varnothing$. Transfer $dp_S$ to $dp_{S\cup T}$. It's easy to precalculate the coefficient, and the time complexity differs from $\mathcal{O}(3^n)$, $\mathcal{O}(n\cdot 3^n)$ to $\mathcal{O}(n^2\cdot 3^n)$, according to the implementation.
The transformation is hard to optimize. Enumerate $T$ and calculate the probability such that vertices in $S$ is only connected with vertices in $T$, which means that the real status $R$ satisfies $S\subseteq R\subseteq (S\cup T)$. Use inclusion and exclusion to calculate the real probability.
List out the coefficient:
$\frac{\displaystyle\prod_{e\in\{1,2,3,\dots,n\}}(1-w_e)\cdot\prod_{e\in(S\cup T)}\frac{1}{1-w_e}\cdot\prod_{e\in \{1,2,\dots,n\}\setminus S}\frac{1}{1-w_e}\cdot\prod_{e\in T}(1-w_e)}{\displaystyle1-\prod_{e\in\{1,2,3,\dots,n\}}(1-w_e)\cdot\prod_{e\in S}\frac{1}{1-w_e}\cdot\prod_{e\in\{1,2,3,\dots,n\}\setminus S}\frac{1}{1-w_e}}$
(Note that $w_e$ denotes the probability of the appearance of the edge $e$)
We can express it as $\mathrm{Const}\cdot f_{S\cup T}\cdot g_S\cdot h_T$. Use a subset convolution to optimize it. The total time complexity is $\mathcal{O}(2^n\cdot n^2)$.
It's easy to see that all $dp_S\neq0$ satisfies $1\in S$, so the time complexity can be $\mathcal{O}(2^{n-1}\cdot n^2)$ if well implemented.
