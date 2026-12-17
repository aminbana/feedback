Notice that $n * a - b$ is strictly less than $10^6$, i.e., it has no more than $5$ digits. The number of characters in the strange calculation $n * a - b$ is equal to $|n| * a - b$, where $|n|$ is the number of digits in n. Let's iterate over the value of $a$, and then determine the boundaries $minB$ and $maxB$ for it, such that $|n| * a > maxB$ and $|n| * a - minB \le 6$. Then:
$minB = |n| * a - 6$
$maxB = |n| * a - 1$
Let's iterate over all $b$ from $minB$ to $maxB$. To quickly check the strange calculation, let's only find its first $|n| * a - b$ digits. This way, we can find all suitable pairs $(a, b)$.
