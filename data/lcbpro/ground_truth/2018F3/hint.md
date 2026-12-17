Solution
Lemma 1
For a fixed starting city, if you can win, this strategy works:
• [Strategy 1] If there is a city on the right whose distance is $t$ and whose deadline is in $t$ turns, go to the right. Otherwise, go to the left.
Proof:
• All constraints on the right hold.
• This strategy minimizes the time to reach any city on the left. So, if any strategy works, this strategy works too.
Corollary
For a fixed starting city, if you can win, this strategy works:
• [Strategy 2] If there is a city whose distance is $t$ and whose deadline is in $t$ turns, go to that direction. Otherwise, go to any direction.
Lemma 2
The valid starting cities are either zero, or all the cities in $I := \cap_{i=1}^n [i - a_i + 1, i + a_i - 1] = [l, r]$.
Proof:
• The cities outside $I$ are losing, because there exists at least one unreachable city.
• Let's start from any city $x$ in $I$, and use Strategy 2.
• You want to show that, for any $x$ in $I$, Strategy 2 can visit all cities in $I$ first, then all the other cities. Then, you can conclude that either all the cities in $I$ are winning, or they are all losing.
• The interval $I$ gives bounds on the $a_i$: specifically, $a_i \geq \max(i-l+1, r-i+1)$. Then, you can verify that visiting the interval $I$ first does not violate Strategy 2.
Corollary
If you use Strategy 1, the first move on the right determines $l$.
$\LARGE O(n^4)$ DP
Let's iterate on the (non-empty) interval $I$. Let's calculate the bounds $a_i \geq \max(i-l+1, r-i+1)$. Note that Strategy 1 is deterministic (i.e., it gives exactly one visiting order for each fixed pair (starting city, $a$)). From now, you will use Strategy 1.
Now you will calculate the number of pairs ($a$, visiting order) such that the cities in $I$ are valid starting cities (and there might be other valid starting cities).
Let's define dp[i][j][k] = number of pairs ($a$, visiting order), restricted to the interval $[i, j]$, where $k =$ "are you forced to go to the right in the next move?". Here are the main ideas to find the transitions:
• If you go from $[i+1, j]$ to $[i, j]$, you must ensure that $a_i \geq \max(i-l+1, r-i+1, j-i+1)$ (because you visit it at time $j-i+1$). Also, $k$ must be $0$.
• If you go from $[i, j-1]$ to $[i, j]$, and you want to make $k = 0$, you must make $a_j = j-i+1$. It means that $j$ was the city that was enforcing you to go to the right.
In my code, the result is stored in int_ans[i][j].
Now you want to calculate the number of pairs ($a$, visiting order) such that the cities in $I$ are the only valid starting cities. This is similar to 2D prefix sums, and it's enough to make int_ans[i][j] -= int_ans[i - 1][j] + int_ans[i][j + 1] - int_ans[i - 1][j + 1].
Since, for a fixed $a$, the visiting order only depends on the starting city, the number of $a$ for the interval $[i, j]$ is now int_ans[i][j] / (j - i + 1).
You have solved $k \geq 1$. The answer for $k = 0$ is just $n^n$ minus all the other answers.
$\LARGE O(n^3)$ DP
In the previous section, you are running the same DP for $O(n^2)$ different "bound arrays" on the $a_i$ (in particular, $O(n)$ arrays for each $k$). Now you want to solve a single $k$ with a single DP.
For a fixed $k$, you can notice that, if you run the DP on an array of length $2n$ instead of $n$, the bound array obtained from $I = [n-k+1, n]$ contains all the bound arrays you wanted as subarrays of length $n$. So you can run the DP and get all the results as dp[i][i + n - 1][0].
$\LARGE O(n^2)$ DP
You still have $O(n^3)$ distinct states in total. How to make "bound arrays" simpler?
It turns out that you can handle $l$ and $r$ differently! You can create bound arrays only based on $r$ (and get $O(n^2)$ distinct states), and find $l$ using the Corollary of Lemma 2. The transitions before finding $l$ are very simple (you always go to the left). So a possible way to get $O(n^2)$ complexity is processing Strategy 1 and the DP in reverse order (from time $n$ to time $1$).
Complexity: $O(n^2)$
