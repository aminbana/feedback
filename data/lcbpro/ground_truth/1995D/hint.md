Hint 1
If letter is chosen as an ending to some case, each occurrence of this letter may in the text can be considered an ending?
Hint 2
The length of the word is something too complex. How can you simplify the restriction?
Answer to Hint 2
The final letter must be an ending of some case and among any $k$ consecutive letters there must be at least one ending.
Hint 3
Now you don't need the text because you can store bitmasks instead of substrings of length $k$. To calculate the bitmasks you can use prefix sums for each of the characters (it will take $O(cn)$ overall).
Hint 4
Now you need to find a bitmask with a minimal number of ones which intersects all the stored bitmasks.
Hint 5
Identify "bad" bitmask instead of "good" ones.
Solution
(Read the hints.) $b$ is bad if there exists stored $a$ such that $a \text{&} b = 0$ which is equivalent to $b$ being a submask of $\text{~}a$. All such b can be found using simple dp on bitmasks. The rest $b$ are good.
Time complexity: $O(c n + c 2^c)$
