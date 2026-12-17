#include <bits/stdc++.h>

const std::size_t N = 500005;

struct Node {
	std::int32_t value;
	std::uint32_t priority = (std::rand() << 16) | std::rand();
	Node* left = nullptr;
	Node* right = nullptr;
	Node* parent = nullptr;
	std::size_t size = 1;

	void Update() {
		size = 1;
		if (left) {
			left->parent = this;
			size += left->size;
		}
		if (right) {
			right->parent = this;
			size += right->size;
		}
	}
};

Node* Merge(Node* a, Node* b) {
	if (a == nullptr) {
		return b;
	}
	if (b == nullptr) {
		return a;
	}
	if (a->priority < b->priority) {
		a->right = Merge(a->right, b);
		a->Update();
		return a;
	}
	b->left = Merge(a, b->left);
	b->Update();
	return b;
}

std::pair<Node*, Node*> Split(Node* a, const std::int32_t position) {
	if (a == nullptr) {
		return {nullptr, nullptr};
	}
	std::size_t left_subtree_size = 0;
	if (a->left != nullptr) {
		left_subtree_size = a->left->size;
	}
	std::pair<Node*, Node*> result;
	if (left_subtree_size >= position) {
		const auto split_result = Split(a->left, position);
		a->left = split_result.second;
		result = std::make_pair(split_result.first, a);
	} else {
		const auto split_result = Split(a->right, position - left_subtree_size - 1);
		a->right = split_result.first;
		result = std::make_pair(a, split_result.second);
	}
	a->Update();
	return result;
}

Node nodes[N];

Node* Add(Node* root, const std::int32_t element) {
	nodes[element] = Node{.value = element};
	return Merge(root, &nodes[element]);
}

std::size_t FindPosition(const std::int32_t element) {
	const Node* node = &nodes[element];
	std::size_t position = (node->left == nullptr ? 0 : node->left->size) + 1;
	while (node->parent != nullptr) {
		const Node* const parent = node->parent;
		if (parent->right != nullptr && parent->right->value == node->value) {
			position += (parent->left == nullptr ? 0 : parent->left->size) + 1;
		}
		node = parent;
	}
	return position;
}

void PrintTree(const Node* const root) {
	if (root == nullptr) {
		return;
	}
	PrintTree(root->left);
	std::cout << root->value << ' ';
	PrintTree(root->right);
}

Node* Rotate(Node* a) {
	if (a == nullptr) {
		return nullptr;
	}
	auto split_result = Split(a, a->size - 1);
	return Merge(split_result.second, split_result.first);
}

Node* DoOperation(Node* root, const std::size_t position) {
	auto split_result1 = Split(root, position);
	auto split_result2 = Split(split_result1.first, position - 1);
	Node* left = Rotate(split_result2.first);
	Node* right = Rotate(split_result1.second);
	return Merge(left, Merge(split_result2.second, right));
}

void solve() {
	std::size_t n; std::cin >> n;
	std::vector<std::int32_t> a(n);
	for (std::size_t i = 0; i < n; i++) {
		std::cin >> a[i];
	}
	{
		std::vector<std::int32_t> rev_b(n);
		for (std::size_t i = 0; i < n; i++) {
			std::int32_t element; std::cin >> element;
			rev_b[element - 1] = i + 1;
		}
		for (std::size_t i = 0; i < n; i++) {
			a[i] = rev_b[a[i] - 1];
		}
	}
	if (n == 1) {
		std::cout << "0\n";
		return;
	}
	if (n == 2 && a[0] == 2) {
		std::cout << "-1\n\n";
		return;
	}
	Node* root = nullptr;
	for (std::size_t i = 0; i < n; i++) {
		root = Add(root, a[i]);
	}
	std::vector<std::size_t> operations;
	operations.reserve(2 * n);
	std::vector<std::int32_t> elements;
	elements.reserve(n);
	std::int32_t element = n;
	if (FindPosition(element) == n) {
		DoOperation(root, 1);
		operations.push_back(1);
	}
	while (element > 0) {
		const auto element_position = FindPosition(element);
		if (element_position < n) {
			DoOperation(root, element_position + 1);
			operations.push_back(element_position + 1);
			elements.push_back(element);
			element--;
		} else {
			if (element == 1) {
				DoOperation(root, 1);
				operations.push_back(1);
				elements.pop_back();
				elements.push_back(1);
				elements.push_back(2);
				element--;
			} else {
				const auto second_element_position = FindPosition(element - 1);
				DoOperation(root, second_element_position + 1);
				operations.push_back(second_element_position + 1);
				if (second_element_position == n - 1 || second_element_position == n - 2) {
					DoOperation(root, 1);
					operations.push_back(1);
					elements.push_back(element);
					elements.push_back(element - 1);
				} else {
					DoOperation(root, second_element_position + 3);
					operations.push_back(second_element_position + 3);
					elements.push_back(element - 1);
					elements.push_back(element);
				}
				element -= 2;
			}
		}
	}
	element = n - 1;
	for (std::size_t i = 1; i < n;) {
		if (elements[i] == element) {
			operations.push_back(n);
			i++;
			element--;
		} else {
			operations.push_back(n - 1);
			operations.push_back(n);
			i += 2;
			element -= 2;
		}
	}
	std::cout << operations.size() << '\n';
	for (const auto operation : operations) {
		std::cout << operation << ' ';
	}
	std::cout << '\n';
}

int main() {
	std::ios_base::sync_with_stdio(false); std::cin.tie(0);
	int t; std::cin >> t; while (t--)
	solve();
	return 0;
}