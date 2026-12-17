Hint 1
If the array contains both odd and even elements, it is impossible to zero the array.
Hint 2
Is there a method to narrow the range of elements after every operation?
Solution
If the array contains both odd and even numbers, it is impossible to zero the array. This is because any operation will maintain the presence of both odd and even elements.
Otherwise, if all elements in the array are either odd or even, it is feasible to zero the array in no more than $31$ operations.
The operation strategy works by iteratively narrowing the range of all elements. Initially, the range of all elements is between $[0, 2^{30}]$. Starting from $x = 2^{29}$, we use each power of $2$ as $x$, reducing the exponent by one each time (i.e., $2^{29}, 2^{28}, \ldots, 2^{0}$). After each operation, the range of all elements is halved, narrowed down to $[0, x]$. Continuing this process, after $30$ operations, all elements will become $0$ or $1$. If all elements are $1$ after $30$ operations, perform one last operation with $x = 1$ to turn all $1$s into $0$s.
