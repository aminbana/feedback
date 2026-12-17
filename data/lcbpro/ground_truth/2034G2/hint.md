Step 1: Verifying the Possibility of Coloring with One Color
It is easy to check if the solution can be achieved with only one color. For any time point $x$, there must be at most one interval containing $x$, since if multiple intervals contain $x$, they must be colored differently.
Step 2: Solving with Three Colors
A simple strategy is to solve the problem using three colors. First we color some intervals with colors 1 and 2, then color other with color 3.
For each step, we find the leftmost point that has not been colored yet, and color the segment that contains this point. We always choose the interval with the largest endpoint that contains the current point.
By coloring the intervals alternately with colors 1 and 2, we ensure that all points are covered by exactly one of these two colors.
Step 3: Checking if Two Colors are Sufficient
Now, we check if we can color the intervals with just two colors.
For some point $x$, suppose we have already colored the intervals $[l_i, r_i]$ with $l_i \leq x$, such that all points before $x$ have a unique color. At each step, we only need to determine which of the intervals that contain $x$ can have a unique color.
The key observation is that if an interval can be uniquely colored at time $x$, it can also remain uniquely colored for all times $t$ such that $x \leq t \leq r_i$.
Lemma:
If an interval $[l_i, r_i]$ can be uniquely colored at time $x$, it can also be uniquely colored at all subsequent times $t$ until $r_i$.
Proof: Consider coloring the intervals at time $x$. Intervals starting at $x + 1$ will be colored with the opposite color to interval $i$, ensuring that the interval remains uniquely colored at time $x+1$ as well.
With this lemma, we can conclude that the changes in the coloring are $O(n)$. It suffices to track the intervals that are added and removed at each point in time.
To efficiently move from time $x$ to $x + 1$, we perform the following steps:
• Remove the intervals that have $r_i = x$ (since they no longer contain $x+1$).
• Add the intervals that have $l_i = x + 1$.
• Update the set of intervals that can be uniquely colored at time $x+1$.
Finally, we observe that only the following points are important for the coloring:
• $l_i$ and $r_i$ for each interval.
• $l_i - 1$ and $r_i + 1$, since these points mark the boundaries where intervals start or end.
Thus, we can compress the numbers to reduce the range of values we need to process.
